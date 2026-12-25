"""The Docs tab's pages in the project's repository, as Markdown under `docs/`, and taken from it again.

- `docs/<page>.md`: a page as anybody reads it on GitHub, its links leading to the C (docs_markdown.py). Written pages
  (written_docs.py) and the ones made from the project's records (docs_view.py), as last built;
- `docs/README.md`: the list of them, which GitHub shows for the folder;
- the index: each written page's title, topic, author, time and file with the checksum it was written with, the names
  of the other files, and the facts agents proposed (doc_facts.py).

Where that is (`_place`): a ROM project's progress folder, with the index in `docs.json`. A full repository keeps its
progress in `progress/`, but its pages go to the `docs/` people look for, at its root. A project that builds from a
public decomp has them in its own repository, committed like its matches, with the index beside them. A file somebody
else put in `docs/` is never written over: the page goes to `docs/decompdecomp-<page>.md`.

The folder may hold more than the database: a page pulled from a teammate, or a file edited by hand. `publish` takes
those in first (`take_in`) and only then writes, so saving never drops what someone else wrote. The newer version wins,
and the other stays in the page's history.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from pathlib import Path
from typing import NamedTuple

from ..network import NetworkError
from . import doc_facts, docs_markdown, repository_git, saves, written_docs

INDEX = "docs.json"
FOLDER = "docs"
PROJECT_INDEX = "docs/decompdecomp-docs.json"  # where the repository is a decomp of its own
README = "README"
FORMAT = 2  # 1: the pages always beside the index, their links as the app writes them
PAGE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
FILE = re.compile(r"docs/[\w-]+\.md")
RETRY_SECONDS = 60  # before a commit that didn't work is tried again
log = logging.getLogger("decompdecomp")


class _Place(NamedTuple):
    home: Path  # the folder the index is in
    index: str
    root: Path  # the folder docs/ is in
    known: dict  # the index there now


def _file(page: str) -> str:
    return f"{FOLDER}/{page}.md"


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _root(folder: Path) -> Path:
    from . import rebuildable_repository
    return folder.parent if folder.name == "progress" and rebuildable_repository.full(folder.parent) else folder


def _at(folder: Path, index: str = INDEX) -> _Place:
    folder = Path(folder)
    return _Place(folder, index, _root(folder) if index == INDEX else folder, _index(folder, index))


def _place(net, slug: str, proj, folder: Path | None) -> _Place | None:
    if net.fork_slug(slug):
        root = Path(proj["root"])
        return _at(root, PROJECT_INDEX) if root.is_dir() else None
    if not net.is_rom(proj):
        return None
    folder = Path(folder) if folder is not None else saves.default_folder(net, slug)
    return _at(folder) if (folder / saves.MANIFEST).is_file() else None


def _written_files(known: dict) -> dict[str, str]:
    """{page: its file} an index names."""
    return {name: entry.get("file") or _file(name) for name, entry in known.get("pages", {}).items() if not entry.get("deleted")}


def _source(net, proj, place: _Place):
    """name -> (label, address from docs/) of a page or of a function whose C is in the repository."""
    from . import build_copies
    store, rom = net.project_store(proj["id"]), net.is_rom(proj)
    # A full repository's build first: a match it holds has no copy in the save, or loses it at the next one.
    built = build_copies.index(place.root) if rom and place.home != place.root else {}

    def target(name: str):
        row = store.one("SELECT name, meta FROM functions WHERE project_id=? AND name=?", proj["id"], name)
        if row is None:
            return None
        if rom:
            places = [place.root / built[name]] if name in built else []
            places += [folder / "src" / saves._source_file(name) for folder in dict.fromkeys((place.home, place.root))]
        else:
            places = [place.root / source] if (source := json.loads(row["meta"] or "{}").get("source")) else []
        found = next((path for path in places if path.is_file()), None)
        return (name, "../" + found.relative_to(place.root).as_posix()) if found else None
    return target


def render(net, slug: str, proj, place: _Place) -> tuple[dict[str, str], dict[str, str]]:
    """(the Markdown files, the index) the save owns, each {path: text}."""
    store = net.project_store(proj["id"])
    rows = written_docs._pages(net, slug, "1")
    made = docs_markdown.generated(net, slug)
    pages = [{"id": r["slug"], "title": r["title"], "topic": r["topic"], "body": written_docs._current(store, r)[0]}
             for r in rows if not r["deleted"]]
    facts = doc_facts.saved_rows(net, slug, proj)
    ours = _files(place)

    def free(name: str) -> str:
        return _file(name) if _file(name) in ours or not (place.root / _file(name)).exists() else _file("decompdecomp-" + name)
    # (a page keeps the file it has: a link to it from elsewhere stays good)
    named = {page["id"]: free(page["id"]) for page in (*pages, *made)}
    titles = {page["id"]: page["title"] for page in (*pages, *made)}
    source = _source(net, proj, place)

    def target(name: str):
        page = name.removeprefix("page:")
        if page != name:
            return (titles[page], named[page].removeprefix(FOLDER + "/")) if page in named else None
        return source(name)
    files = {named[page["id"]]: f"# {page['title']}\n\n{docs_markdown.linked(page['body'], target, group is pages)}\n"
             for group in (pages, made) for page in group}
    index = {}
    for row in rows:
        if row["deleted"]:  # said, so another computer's copy of the page goes too
            index[row["slug"]] = {"deleted": True, "updated_at": row["updated_at"]}
            continue
        file = named[row["slug"]]
        index[row["slug"]] = {"title": row["title"], "topic": row["topic"], "by": row["author"], "file": file,
                              "updated_at": row["updated_at"], "open_to_agents": bool(row["open_to_agents"]),
                              "sha256": _digest(files[file]),
                              **({"checked": check} if (check := written_docs._check_of(store, row)[0]) else {}),
                              "cites": written_docs.saved_cites(store, proj["id"], written_docs._cites(store, row))}
    if not index and not facts and not made:
        return {}, {}
    generated = [named[page["id"]] for page in made]
    if files:
        listed = [[{**page, "file": named[page["id"]].removeprefix(FOLDER + "/")} for page in group] for group in (pages, made)]
        generated.append(free(README))
        files[generated[-1]] = docs_markdown.contents(proj["name"], *listed)
    return files, {place.index: json.dumps({
        "format": FORMAT, "game": net.cfg(proj).get("rom", {}).get("sha1"), "pages": dict(sorted(index.items())),
        "generated": sorted(generated), **({"facts": facts} if facts else {})}, indent=1) + "\n"}


def _index(folder: Path, name: str = INDEX) -> dict:
    path = Path(folder) / name
    if not path.is_file():
        return {}
    try:
        index = json.loads(path.read_text(encoding="utf-8"))
        pages, generated = index["pages"], index.get("generated", [])
        if not isinstance(pages, dict) or any(not PAGE.fullmatch(name) or not isinstance(entry, dict)
                                              or not isinstance(entry.get("updated_at"), (int, float))
                                              or not FILE.fullmatch(str(entry.get("file") or _file(name)))
                                              or not written_docs.valid_check(entry.get("checked"))
                                              for name, entry in pages.items()):
            raise ValueError("pages must be an object of pages")
        if not isinstance(generated, list) or any(not isinstance(file, str) or not FILE.fullmatch(file) for file in generated):
            raise ValueError("generated must be a list of pages' files")
        if not doc_facts.valid(index.get("facts", {})):
            raise ValueError("facts must be an object of facts")
        return index
    except (OSError, ValueError, KeyError, TypeError):
        where = "the progress folder" if name == INDEX else "the project's repository"
        raise NetworkError(f"Fix {name} in {where}, or remove it, before saving or opening its Docs pages.") from None


def _beside(place: _Place) -> bool:
    """Whether the pages are in the index's own folder: always, before full repositories had them at their root."""
    return place.home == place.root or place.known.get("format") == 1


def _files(place: _Place) -> set[str]:
    """The Markdown files, from the folder docs/ is in, that an earlier save wrote."""
    files = set()
    if place.home == place.root or not _beside(place):
        files = {*_written_files(place.known).values(), *place.known.get("generated", [])}
    if place.home != place.root:  # a flat save made into a full repository left its docs/ where they belong now
        flat = _index(place.root)
        files |= {*_written_files(flat).values(), *flat.get("generated", [])}
    return files


def _in_place(place: _Place) -> tuple[set[str], set[str]]:
    """(what the save has beside the index, what it has at the repository's root when that is another folder)."""
    if place.home == place.root:
        return ({place.index} | _files(place) if place.known else set()), set()
    beside = {place.index} | (set(_written_files(place.known).values()) if _beside(place) else set()) if place.known else set()
    return beside, _files(place)


def owned(folder: Path) -> set[str]:
    """The files in a progress folder that a previous save's index says it wrote."""
    return _in_place(_at(folder))[0]


def at_root(folder: Path) -> set[str]:
    """A full repository's Docs pages, which are beside its progress folder and not in it."""
    return _in_place(_at(folder))[1]


def take_in(net, slug: str, folder: Path | None = None) -> int:
    """Take the folder's pages and facts that are newer than the database's, or were edited by hand. Returns how many."""
    proj = net.project_row(slug, sync=False)
    if net.fork_slug(slug):
        place = _place(net, slug, proj, None)
    else:
        place = _at(folder) if folder is not None and net.is_rom(proj) else None
    index = place.known if place is not None else {}
    if not index:
        return 0
    if index.get("game") not in (None, net.cfg(proj).get("rom", {}).get("sha1")):
        raise NetworkError(f"The saved {place.index} belongs to another game.")
    here = {row["slug"]: row for row in written_docs._pages(net, slug, "1")}
    base = place.home if _beside(place) else place.root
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
        file = entry.get("file") or _file(name)
        path = base / file
        if not path.is_file() or path.is_symlink():
            continue
        text = path.read_text(encoding="utf-8")
        by_hand = _digest(text) != entry.get("sha256")
        if not newer and not by_hand:
            continue
        heading, _, rest = docs_markdown.unlinked(text).partition("\n")
        title, body = (heading[2:], rest) if heading.startswith("# ") else (entry.get("title") or name, docs_markdown.unlinked(text))
        topic = entry.get("topic") if entry.get("topic") in written_docs.TOPICS else "other"
        try:
            title, topic, body = written_docs._checked(title, topic, body)
        except NetworkError as why:
            raise NetworkError(f"{file} can't be used. {why}") from None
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


def _write(folder: Path, files: dict[str, str], before: set[str]) -> bool:
    previous = {name: (folder / name).read_text(encoding="utf-8") for name in before if (folder / name).is_file()}
    return files != previous and saves._publish(folder, files, previous, chosen=True)


def publish(net, slug: str, folder: Path | None = None) -> bool:
    """Write the pages to the project's repository (for a ROM project, only where it already has a progress manifest)."""
    proj = net.project_row(slug, sync=False)
    place = _place(net, slug, proj, folder)
    if place is None:
        return False
    take_in(net, slug, place.home)
    files, index = render(net, slug, proj, place)
    beside, root = _in_place(place)
    if place.home == place.root:
        # The pages first: an index that names a page not written yet would call the old text a hand edit
        wrote = _write(place.root, files, beside - {place.index}) | _write(place.home, index, beside & {place.index})
    else:
        wrote = _write(place.root, files, root) | _write(place.home, index, beside)
        if (place.root / INDEX).is_file():  # the flat save's index, before it was made a full repository
            (place.root / INDEX).unlink()
    if wrote:
        net.__dict__.setdefault("_docs_commits", {}).pop(slug, None)
        if net.fork_slug(slug):
            _commit_project(net, proj, set(files) | set(index), beside)
    return wrote


def _commit_project(net, proj, files: set[str], before: set[str]) -> None:
    """A decomp's own repository: a commit of only these files, on the project's branch, like a match's."""
    _, fp, _ = net.forks.get(proj["slug"])
    gone = [name for name in before - files if fp.git("ls-files", "--error-unmatch", "--", name)[0]]
    net.forks._commit_paths(proj, fp, sorted({*files, *gone}), "Update the Docs pages")


def saved(net, slug: str, folder: Path | None = None) -> None:
    """After a page changed: mirror it into the repository. The page is safe in the database either way, and
    the next save tries again."""
    try:
        publish(net, slug, folder)
    except (OSError, UnicodeError, NetworkError) as error:
        log.warning("couldn't save the Docs pages of %s to its repository: %s", slug, error)


def bring_up_to_date(net, slug: str) -> None:
    """Before a commit or a publish: the pages from the project's records built again if they are a day old, and saved."""
    docs_markdown.refresh(net, slug)
    saved(net, slug)


def arrived(net, slug: str) -> None:
    """A decomp's repository was just measured: take in the pages a clone or a pull brought. One look at a file's time
    when nothing did."""
    proj = net.project_row(slug, sync=False)
    path, seen = Path(proj["root"]) / PROJECT_INDEX, net.__dict__.setdefault("_docs_arrived", {})
    try:
        if not path.is_file() or seen.get(slug) == (at := path.stat().st_mtime_ns):
            return
        restore(net, slug)
        seen[slug] = at
    except (OSError, UnicodeError, NetworkError) as error:
        log.warning("couldn't read the Docs pages in the repository of %s: %s", slug, error)


def restore(net, slug: str, folder: Path | None = None, log_fn=print) -> int:
    taken = take_in(net, slug, folder)
    if taken:
        log_fn(f"docs: {taken} written page(s) and fact(s) restored")
    return taken


# ---------------------------------------------------------------------------------------------- commits

def capture(folder: Path, root: Path, head: str = "") -> tuple[dict[str, bytes], set[str]]:
    """(every Docs file of the progress folder as it is, all their paths with the ones the last commit still has), from
    the repository's root."""
    place = _at(folder)
    beside, docs = _in_place(place)
    prefix = place.home.resolve().relative_to(root).as_posix()
    prefix = "" if prefix == "." else prefix + "/"
    above = "" if place.root.resolve() == root else place.root.resolve().relative_to(root).as_posix() + "/"
    paths = {prefix + name for name in beside} | {above + name for name in docs}
    files = {name: (root / name).read_bytes() for name in paths if (root / name).is_file() and not (root / name).is_symlink()}
    if head:
        tracked = set(repository_git.git(root, "ls-tree", "-r", "--name-only", "-z", head).split("\0"))
        for name in {prefix + INDEX, above + INDEX} & tracked:
            try:
                known = json.loads(repository_git.git(root, "show", f"{head}:{name}"))
                listed = {*_written_files(known).values(), *known.get("generated", [])}
            except (ValueError, AttributeError, TypeError):
                continue
            if known:
                listed = {file for file in listed if FILE.fullmatch(str(file))}
                paths |= {name} | {(name.removesuffix(INDEX) if known.get("format") == 1 else above) + file for file in listed}
        paths = set(files) | paths & tracked
    return files, paths


def commit_pending(net, slug: str, output=log.info) -> str | None:
    """Commit changed pages to the linked progress checkout, where automatic commits are on. Asked every second by the
    commit worker, so a project whose pages didn't change since is one look in memory."""
    from . import playthrough_saves, repository_operations, repository_progress, repository_sync
    done = net.__dict__.setdefault("_docs_commits", {})
    if time.monotonic() < done.get(slug, 0):
        return None
    proj = net.project_row(slug, sync=False)
    target = playthrough_saves._commit_settings(net.cfg(proj)) if proj is not None and net.is_rom(proj) else None
    if target is None:
        return None
    done[slug] = time.monotonic() + RETRY_SECONDS
    lock = net.progress._project_lock(slug)
    if not lock.acquire(blocking=False):
        done.pop(slug, None)
        return None
    try:
        root = repository_sync.checkout(target[0], clean=False)
        folder = saves.default_folder(net, slug).resolve()
        if (not (folder / saves.MANIFEST).is_file() or not repository_progress.linked_checkout(net, slug, root)
                or repository_git.git(root, "symbolic-ref", "--quiet", "HEAD") != target[1]):
            return None
        with repository_operations.operation(root, slug, "Committing Docs pages", output) as op_log:
            if op_log is None:
                return None
            head = repository_git.git(root, "rev-parse", "HEAD")
            files, paths = capture(folder, root, head)
            commit = repository_progress.commit_snapshot(root, files, paths, op_log, expected_head=head, expected_branch=target[1],
                                                         message="Update the Docs pages") if paths else head
            done[slug] = float("inf")  # until the pages change again (publish)
            return commit if commit != head else None
    except (NetworkError, OSError, ValueError) as error:
        log.warning("Could not commit the Docs pages of %s: %s", slug, error)
        return None
    finally:
        lock.release()
