"""Matches a full repository's build already holds, so its progress save doesn't keep a second copy.

A full decompilation repository (app/rebuildable_repository.py) keeps the game's source in its root `src/`, written
by Sync to Git repository (app/repository_sync.py), and the app's save nested in `progress/`. That save used to hold
every matched function's C again in `progress/src/`: two copies of each, one of them in no folder at all. Now the
save keeps only what the build doesn't hold yet: drafts in `best/`, and a match until the sync has put that same C in
the build. A match the build holds is listed in the save's manifest with `build`, its path in the repository, and
read from there when a project is restored or a progress commit is pulled.

The rule is safe in one direction only, on purpose: the build's copy counts only when it is the same C as the
project's match (what the sync or the export wrapped it in aside: `strip`), so a match the sync hasn't added, a newer re-match, or a
file someone edited in the build keeps its copy in `progress/src/`.
"""
from __future__ import annotations

import json
import os
import re
import threading
from pathlib import Path

_WRAP = re.compile(r'\A#include "decompdecomp_sync_[0-9a-f]+\.h"\n#line 1 "func\.c"\n')
_SYNC_HEADER = re.compile(r'"decompdecomp_sync_[0-9a-f]+\.h"')
# What rom/export.exported_source puts first: the compiler's own prelude (toolchains.source_prelude: the EE compiler's
# alignment, KMC's label for a function that wasn't its file's first, the guarded DECOMP_ intrinsics) and the header.
# Every file of a repository's first export has it, and taken for a difference, a new repository kept a second copy of
# every match in progress/src/.
_EXPORT = re.compile(r'\A(?:__asm__\("\.text\\n\.align 3"\);\n)?(?:__asm__\("\\n\.Lafter_function:"\);\n)?'
                     r'(?:#ifndef DECOMP_\w+\n(?:#.*\n)*)?'
                     r'#include "(common(?:_\w+)?\.h)"\n\n')
_lock = threading.Lock()
_index_cache: dict[str, tuple] = {}
_same_cache: dict[tuple, bool] = {}


def root_of(folder) -> Path | None:
    """The full repository a progress folder is nested in, or None (a save of its own keeps every match). The folder's
    own manifest may not be written yet: a new repository's first save is rendered beside its build."""
    if folder is None:
        return None
    folder = Path(folder)
    if folder.name != "progress":
        return None
    root = folder.parent
    return root if (root / "build.json").is_file() and (root / "build.py").is_file() else None


def strip(text: str, named: dict | None = None) -> str:
    """A build file's C as the project holds it: without the header and `#line` the sync wrote before it, or the
    prelude and header the export did, and with the numbers the export wrote as names (`named`, below) put back."""
    unwrapped, count = _WRAP.subn("", text, count=1)
    if count:
        return _SYNC_HEADER.sub('"context.h"', unwrapped)
    if (head := _EXPORT.match(text)) is None:
        return _SYNC_HEADER.sub('"context.h"', text)
    body = re.sub(rf'(?m)^#include "{re.escape(head[1])}"', '#include "context.h"', text[head.end():])
    return _unnamed(body, named)


def _unnamed(text: str, named) -> str:
    """The C before an export wrote its addresses as names (consoles/gba/export.py `_with_names`), by the record it
    left in build.json: {"declared": the lines it added first, "numbers": [[name, the number as it was written]]}.
    A file edited since no longer fits its record: it stays as it is, and so differs from the match."""
    if not isinstance(named, dict) or not named.get("numbers"):
        return text
    declared, numbers = named.get("declared") or "", named["numbers"]
    names = "|".join(sorted({re.escape(name) for name, _ in numbers}))
    found = re.findall(rf"\(\(u32\)({names})\)", text)
    if not text.startswith(declared) or found != [name for name, _ in numbers]:
        return text
    literals = iter(literal for _, literal in numbers)
    return re.sub(rf"\(\(u32\)({names})\)", lambda _: next(literals), text[len(declared):])


def index(root: Path) -> dict[str, str]:
    """Function name -> its file in the build (build.json's `c`, else its segment's folder), for files that exist."""
    return _entries(root)[0]


def _entries(root: Path) -> tuple[dict[str, str], dict[str, dict]]:
    """`index`, and each file's record of the numbers its export wrote as names (`_unnamed`)."""
    manifest = root / "build.json"
    try:
        info = manifest.stat()
    except OSError:
        return {}, {}
    key = (info.st_mtime_ns, info.st_size)
    with _lock:
        cached = _index_cache.get(os.fspath(root))
    if cached and cached[0] == key:
        return cached[1]
    try:
        functions = json.loads(manifest.read_text(encoding="utf-8")).get("functions") or []
    except (OSError, ValueError):
        return {}, {}
    found, named = {}, {}
    for fn in functions:
        if not isinstance(fn, dict) or not isinstance(fn.get("name"), str):
            continue
        relative = fn.get("c") or (f"src/{fn['seg']}/{fn['name']}.c" if fn.get("seg") else None)
        if isinstance(relative, str) and relative.startswith("src/") and ".." not in relative.split("/"):
            found[fn["name"]] = relative
            if fn.get("named"):
                named[relative] = fn["named"]
    with _lock:
        _index_cache[os.fspath(root)] = (key, (found, named))
    return found, named


def read(root: Path, relative: str) -> str | None:
    """The project's C of a build file, or None when it isn't there (or the path leaves the build's src/)."""
    parts = relative.split("/") if isinstance(relative, str) else []
    if not parts or parts[0] != "src" or ".." in parts or "" in parts or "\\" in relative:
        return None
    try:
        return strip((root / relative).read_text(encoding="utf-8"), _entries(root)[1].get(relative))
    except (OSError, UnicodeError):
        return None


def same(build_text: str | None, source: str | None) -> bool:
    return build_text is not None and source is not None and build_text.rstrip("\n") == source.rstrip("\n")


def fingerprint(row) -> tuple:
    """What changes when a match's C does, without reading its (possibly packed) text."""
    return (row["matched_at"], row["fp_length"], row["fp_head"], row["fp_tail"])


def in_build(net, pid: int, root: Path | None) -> dict[str, str]:
    """Matched function name -> its build path, for each match whose C the build already holds unchanged."""
    if root is None:
        return {}
    files = index(root)
    if not files:
        return {}
    store = net.project_store(pid)
    rows = store.all("SELECT name, matched_at, length(matched_source) AS fp_length, "
                     "substr(matched_source, 1, 64) AS fp_head, substr(matched_source, -64) AS fp_tail "
                     "FROM functions WHERE project_id=? AND status='matched' AND matched_source IS NOT NULL "
                     "AND matched_source != ''", pid)
    answer, unknown = {}, {}
    for row in rows:
        relative = files.get(row["name"])
        if relative is None:
            continue
        try:
            info = os.stat(root / relative)
        except OSError:
            continue
        key = (os.fspath(root), pid, row["name"], relative, info.st_mtime_ns, info.st_size, fingerprint(row))
        with _lock:
            known = _same_cache.get(key)
        if known is None:
            unknown[row["name"]] = (relative, key)
        elif known:
            answer[row["name"]] = relative
    if unknown:
        from .saves import _function_rows
        names = sorted(unknown)
        for start in range(0, len(names), 400):
            for row in _function_rows(net, pid, sources=True, names=names[start:start + 400]):
                relative, key = unknown[row["name"]]
                result = same(read(root, relative), row["matched_source"])
                with _lock:
                    if len(_same_cache) > 200_000:
                        _same_cache.clear()
                    _same_cache[key] = result
                if result:
                    answer[row["name"]] = relative
    return answer


def drop(net, slug: str) -> int:
    """Have the project's next save drop the copies of matches the build has come to hold since the last one, and how
    many there are. The build is outside the save, so nothing in the database said it changed: the copies stayed
    until some later match or rename, and a repository nobody worked on again kept them for good."""
    from . import saves
    folder = saves.default_folder(net, slug)
    proj = net.project_row(slug)
    held = in_build(net, proj["id"], root_of(folder))
    left = sum((folder / "src" / saves._source_file(name)).is_file() for name in held)
    if left:
        with net.project_store(proj["id"]).tx() as db:
            db.execute("INSERT OR IGNORE INTO progress_dirty(project_id) VALUES(?)", (proj["id"],))
            db.execute("UPDATE progress_dirty SET token=lower(hex(randomblob(16))), metadata=1 WHERE project_id=?",
                       (proj["id"],))
    return left
