"""The Docs tab's written pages (written_docs.py) saved with a ROM project's progress, and taken from it again.

They go beside the functions' C in files of their own, like the playthroughs (playthrough_saves.py), so the manifest and
its two-way sync stay as they are:
- `docs/<page>.md`: the page as Markdown, readable on GitHub;
- `docs.json`: each page's title, topic, author and time, and the checksum of the file as it was written; and the facts
  agents proposed (doc_facts.py).

The folder may hold more than the database: a page pulled from a teammate, or a file edited by hand. `publish` takes
those in first (`take_in`) and only then writes, so saving never drops what someone else wrote. The newer version wins,
and the other stays in the page's history.

A project that builds from a public decomp has no progress folder: its pages stay in the app's database.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from pathlib import Path

from ..network import NetworkError
from . import doc_facts, saves, written_docs

INDEX = "docs.json"
FOLDER = "docs"
FORMAT = 1
PAGE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
log = logging.getLogger("decompdecomp")


def _file(page: str) -> str:
    return f"{FOLDER}/{page}.md"


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _project(net, slug: str):
    if net.fork_slug(slug):
        return None
    proj = net.project_row(slug, sync=False)
    return proj if net.is_rom(proj) else None


def render(net, slug: str, proj) -> dict[str, str]:
    """Every file the save owns for the project's written pages."""
    files, index = {}, {}
    for row in written_docs._pages(net, slug, "1"):
        if row["deleted"]:  # said, so another computer's copy of the page goes too
            index[row["slug"]] = {"deleted": True, "updated_at": row["updated_at"]}
            continue
        store = net.project_store(proj["id"])
        body, _ = written_docs._current(store, row)
        text = f"# {row['title']}\n\n{body}\n"
        files[_file(row["slug"])] = text
        index[row["slug"]] = {"title": row["title"], "topic": row["topic"], "by": row["author"],
                              "updated_at": row["updated_at"], "open_to_agents": bool(row["open_to_agents"]),
                              "sha256": _digest(text),
                              **({"checked": check} if (check := written_docs._check_of(store, row)[0]) else {}),
                              "cites": written_docs.saved_cites(store, proj["id"], written_docs._cites(store, row))}
    facts = doc_facts.saved_rows(net, slug, proj)
    if index or facts:
        files[INDEX] = json.dumps({"format": FORMAT, "game": net.cfg(proj).get("rom", {}).get("sha1"),
                                   "pages": dict(sorted(index.items())),
                                   **({"facts": facts} if facts else {})}, indent=1) + "\n"
    return files


def _index(folder: Path) -> dict:
    path = Path(folder) / INDEX
    if not path.is_file():
        return {}
    try:
        index = json.loads(path.read_text(encoding="utf-8"))
        pages = index["pages"]
        if not isinstance(pages, dict) or any(not PAGE.fullmatch(name) or not isinstance(entry, dict)
                                              or not isinstance(entry.get("updated_at"), (int, float))
                                              or not written_docs.valid_check(entry.get("checked"))
                                              for name, entry in pages.items()):
            raise ValueError("pages must be an object of pages")
        if not doc_facts.valid(index.get("facts", {})):
            raise ValueError("facts must be an object of facts")
        return index
    except (OSError, ValueError, KeyError, TypeError):
        raise NetworkError(f"Fix {INDEX} in the progress folder, or remove it, before saving or opening its Docs pages.") from None


def owned(folder: Path) -> set[str]:
    """The files a previous save's index says it wrote."""
    index = _index(folder)
    return {INDEX} | {_file(name) for name, entry in index["pages"].items() if not entry.get("deleted")} if index else set()


def take_in(net, slug: str, folder: Path) -> int:
    """Take the folder's pages and facts that are newer than the database's, or were edited by hand. Returns how many."""
    proj = _project(net, slug)
    index = _index(folder) if proj is not None else {}
    if not index:
        return 0
    if index.get("game") not in (None, net.cfg(proj).get("rom", {}).get("sha1")):
        raise NetworkError(f"The saved {INDEX} belongs to another game.")
    here = {row["slug"]: row for row in written_docs._pages(net, slug, "1")}
    taken = 0
    for name, entry in index["pages"].items():
        row, at = here.get(name), entry["updated_at"]
        newer = row is None or at > row["updated_at"]
        if entry.get("deleted"):
            if newer and row is not None and not row["deleted"]:
                with net.project_store(proj["id"]).tx() as db:
                    db.execute("UPDATE doc_pages SET deleted=1, updated_at=? WHERE id=?", (at, row["id"]))
                taken += 1
            continue
        path = Path(folder) / _file(name)
        if not path.is_file() or path.is_symlink():
            continue
        text = path.read_text(encoding="utf-8")
        by_hand = _digest(text) != entry.get("sha256")
        if not newer and not by_hand:
            continue
        heading, _, rest = text.partition("\n")
        title, body = (heading[2:], rest) if heading.startswith("# ") else (entry.get("title") or name, text)
        topic = entry.get("topic") if entry.get("topic") in written_docs.TOPICS else "other"
        try:
            title, topic, body = written_docs._checked(title, topic, body)
        except NetworkError as why:
            raise NetworkError(f"{_file(name)} in the progress folder can't be used. {why}") from None
        if row is not None and not row["deleted"]:
            now, _ = written_docs._current(net.project_store(proj["id"]), row)
            if (title, body) == (row["title"], now):
                if newer and not by_hand:
                    written_docs.take_check(net, proj, row, entry)
                    taken += 1
                continue
        written_docs._put(net, proj, row, name, title, topic, body, "" if by_hand else str(entry.get("by") or ""),
                          bool(entry.get("open_to_agents")), at=time.time() if by_hand else at, stamps=None if by_hand else entry.get("cites"),
                          check=None if by_hand else entry.get("checked"))
        taken += 1
    return taken + doc_facts.take_in(net, slug, proj, index.get("facts", {}))


def publish(net, slug: str, folder: Path | None = None) -> bool:
    """Write the pages to the progress folder (only when it already holds a progress manifest)."""
    proj = _project(net, slug)
    if proj is None:
        return False
    folder = Path(folder) if folder is not None else saves.default_folder(net, slug)
    if not (folder / saves.MANIFEST).is_file():
        return False
    take_in(net, slug, folder)
    files = render(net, slug, proj)
    previous = {name: (folder / name).read_text(encoding="utf-8") for name in owned(folder) if (folder / name).is_file()}
    if files == previous:
        return False
    return saves._publish(folder, files, previous, chosen=True)


def saved(net, slug: str) -> None:
    """After a page changed: mirror it into the progress folder. The page is safe in the database either way, and
    the next save tries again."""
    try:
        publish(net, slug)
    except (OSError, UnicodeError, NetworkError) as error:
        log.warning("couldn't save the Docs pages of %s to its progress folder: %s", slug, error)


def restore(net, slug: str, folder: Path, log_fn=print) -> int:
    taken = take_in(net, slug, folder)
    if taken:
        log_fn(f"docs: {taken} written page(s) and fact(s) restored")
    return taken
