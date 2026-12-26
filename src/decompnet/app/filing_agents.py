"""File polished functions: a helper task that sorts a ROM project's polished functions into source folders.

Projects polished before functions had folders (app/source_folders.py) have hundreds of named, described functions
all exported under `src/<segment>/`. Filing one changes only where the export writes its C, never its code, so this
helper doesn't compile or judge: it reads names and descriptions, and files whole source files at a time. The files
are guessed from the linker's padding (app/source_files.py), and a helper has the ones it was given to itself: two
helpers on Aero Fighters Assault both filed 1,627 functions, a quarter of them in different places, and the last one
won. Any model will do; a cheap one is enough.

Refiling: the user can have one folder done again (a third of that game was in `object`). The functions in it are
listed in `refile_queue` when the first helper starts, and each leaves the list once a helper has answered for it, so a
run that was stopped goes on where it was. Until then a function stays where it is, and its folder counts for nothing
when its file is looked at. Refiling helpers touch only functions on the list.
"""
from __future__ import annotations

import json
import threading
import time

from ..network import NetworkError
from . import source_files, source_folders

TASK = "filing"
TOOLS = frozenset({"project_info", "list_unfiled", "set_source_folders", "set_source_folder", "get_function", "guide"})
REQUIRED = frozenset({"project_info", "list_unfiled", "set_source_folders"})
BATCH = 40
PROMPT = (
    "You are a decompdecomp helper sorting the polished functions of {title}, a game the user owns, into source "
    "folders, so its exported C reads like a game's source tree (src/audio/sfx/..., src/player/...). The game's code "
    "is private: never publish it. Filing changes only where a function's C is written, never its code.\n"
    "Loop: call list_unfiled() for a batch: polished functions with no folder, grouped by the source file they probably "
    "came from, with what else is in that file. They are reserved for you, so other helpers get other files. Work out "
    "what each file is about from its larger functions, and give the whole file one folder; a function goes elsewhere "
    "only when it clearly belongs to another part of the game. A long file may be several files with nothing between "
    "them: split it where the subject changes, into runs of neighbours. Empty callbacks, getters and setters go with "
    "their file whatever their names say: 'obj' in a name is no reason for a folder called object. "
    "Reuse existing folders; make a new one only for a subsystem none fits, short and lower-case (audio, player, "
    "gfx/dl, libultra). Then call set_source_folders with a JSON object mapping each function to its folder; leave "
    "out a function you can't place yet (read it with get_function if the description isn't enough). Do up to {count} "
    "batches, then end; when list_unfiled says nothing is left, end the session."
)

REFILE_PROMPT = (
    "\nThis is a refile. The user wants the folder src/{folder}/ sorted again, because it collected functions that "
    "belong elsewhere. list_unfiled gives you what is in it, by source file, with where the rest of each file is; "
    "only those can be moved. Give every function listed a folder: another one, a subfolder of {folder}, or "
    "{folder} again for one that really is about that and nothing more precise. To leave one where it is, name the "
    "folder it is in: that counts as done. Don't put a function in {folder} just because its name shares a word with it."
)
REFILE_SCHEMA = (
    "CREATE TABLE IF NOT EXISTS refile_queue(project_id INTEGER NOT NULL, function_id INTEGER NOT NULL, "
    "folder TEXT NOT NULL, PRIMARY KEY(project_id, function_id, folder))"
)


def _project(net, slug: str):
    if net.fork_slug(slug):
        raise NetworkError("Filing functions into folders is for ROM projects: a forked project keeps its own files.")
    proj = net._project(slug)
    if not net.is_rom(proj):
        raise NetworkError("Filing functions into folders is for ROM projects.")
    return proj


_UNFILED = ("FROM functions WHERE project_id=? AND readable=1 AND status='matched' "
            "AND (source_folder IS NULL OR source_folder='')")


_INSIDE = "(f.source_folder=? OR substr(f.source_folder, 1, length(?) + 1)=? || '/')"  # (LIKE would read a _ in a name)


def _queued(net, pid: int, folder: str) -> set[int]:
    """The functions of a refile no helper has answered for, still in the folder: one moved meanwhile is done."""
    store = net.project_store(pid)
    if not store.one("SELECT 1 FROM sqlite_master WHERE type='table' AND name='refile_queue'"):
        return set()
    return {r["id"] for r in store.all(
        "SELECT f.id FROM refile_queue q JOIN functions f ON f.id=q.function_id WHERE q.project_id=? AND q.folder=? "
        f"AND f.gone_mark IS NULL AND {_INSIDE}", pid, folder, folder, folder, folder)}


def start_refile(net, slug: str, folder: str) -> int:
    """Queue what is in a folder and its subfolders, or go on with the refile of it that isn't finished."""
    proj = _project(net, slug)
    pid = proj["id"]
    if waiting := len(_queued(net, pid, folder)):
        return waiting
    with net.project_store(pid).tx() as db:
        db.execute(REFILE_SCHEMA)
        db.execute("DELETE FROM refile_queue WHERE project_id=? AND folder=?", (pid, folder))
        return db.execute("INSERT INTO refile_queue SELECT f.project_id, f.id, ? FROM functions f WHERE f.project_id=? "
                          f"AND f.gone_mark IS NULL AND f.vram IS NOT NULL AND {_INSIDE}",
                          (folder, pid, folder, folder, folder)).rowcount


def _refiling(net, agent) -> str:
    session = scope(net, agent)
    return session.options.get("refile_folder", "") if session is not None else ""


def left(net, slug: str, refile: str = "") -> int:
    proj = _project(net, slug)
    if refile:
        return len(_queued(net, proj["id"], refile))
    return net.project_store(proj["id"]).one(f"SELECT COUNT(*) AS n {_UNFILED}", proj["id"])["n"]


def configure(net, slug, options, count):
    if options.get("task") != TASK:
        return options
    if folder := source_folders.normalise(str(options.get("refile_folder") or "")):
        if not start_refile(net, slug, folder):
            raise ValueError(f"No function is filed in src/{folder}/, so there is nothing to refile.")
        return options | {"refile_folder": folder}
    if not left(net, slug):
        raise ValueError("Every polished function in this project is already filed in a source folder.")
    return options


def bind(net, session, agent):
    if session.options.get("task") == TASK:
        net.__dict__.setdefault("_filing_agents", {})[agent.id] = session


def scope(net, agent):
    return getattr(net, "_filing_agents", {}).get(agent.id) if agent is not None else None


def guard(net, agent, slug, name, args):
    if scope(net, agent) and name not in TOOLS:
        raise NetworkError(f"Filing helpers sort functions into source folders: {name} isn't one of their tools.")


RESERVED_SECONDS = 15 * 60
_reserved: dict[tuple[str, int, int], list] = {}  # (home, project, function) -> [agent, until, shown to it already]
_reserving = threading.Lock()


def _key(net, pid: int, function_id: int) -> tuple[str, int, int]:
    return str(net.store.path), pid, function_id


def _held(net, pid: int, function_id: int, now: float) -> list | None:
    held = _reserved.get(_key(net, pid, function_id))
    return held if held is not None and held[1] > now else None


def _look(net, pid: int, refile: str) -> tuple[list[list[dict]], set[int]]:
    """The project's guessed files, and which functions this kind of helper is to file. In a refile those have no
    folder here (`was` has it), so the one in question isn't taken as evidence for itself."""
    found = source_files.files(net, pid)
    if not refile:
        return found, {f["id"] for file in found for f in file
                       if f["readable"] and f["status"] == "matched" and not f["source_folder"]}
    wanted = _queued(net, pid, refile)
    for file in found:
        for f in file:
            if f["id"] in wanted:
                f["was"], f["source_folder"] = f["source_folder"], None
    return found, wanted


def _settle(net, agent, pid: int, refile: str = "") -> int:
    """File the tiny functions (empty callbacks, getters) of files that have a folder with the rest of their file. In a
    refile, once a helper has answered for all the file's others: until then what else is in it says too little."""
    moves = []
    found, wanted = _look(net, pid, refile)
    for file in found:
        if refile and any(f["id"] in wanted and not source_files.tiny(f) for f in file):
            continue
        moves += [(folder, f) for f in file if f["id"] in wanted and source_files.tiny(f)
                  and (folder := source_files.folder_for(file, f))]
    if moves:
        with net.project_store(pid).tx() as db:
            for folder, f in moves:
                db.execute("UPDATE functions SET source_folder=? WHERE id=? AND source_folder IS ?", (folder, f["id"], f.get("was")))
                if refile:
                    db.execute("DELETE FROM refile_queue WHERE project_id=? AND function_id=?", (pid, f["id"]))
                if agent is not None:
                    net._event(db, pid, agent.id, "source_folder", f"{f['name']} -> {folder}")
    return len(moves)


def _batch(net, agent, pid: int, found: list[list[dict]], wanted: set[int], limit: int) -> tuple[list[tuple[list, list]], bool]:
    """Whole files with functions to file, up to `limit` functions, reserved for this agent; then whether they are only
    ones it was shown before and left out."""
    now, mine = time.time(), agent.id if agent is not None else None
    with _reserving:
        for key in [k for k, held in _reserved.items() if held[1] <= now]:
            del _reserved[key]
        fresh, again = [], []
        for file in found:
            held = {f["id"]: _held(net, pid, f["id"], now) for f in file if f["id"] in wanted}
            if any(h and h[0] != mine for h in held.values()):
                continue  # another helper has this file
            new = [f for f in file if f["id"] in held and not (held[f["id"]] and held[f["id"]][2])]
            if new:
                fresh.append((file, new))
            elif held:
                again.append((file, [f for f in file if f["id"] in held]))
        chosen, room = [], limit
        for file, todo in fresh or again:
            if chosen and len(todo) > room:
                break
            chosen.append((file, todo[:room]))
            for f in todo:  # all of the file, though a long one is shown a part at a time
                _reserved[_key(net, pid, f["id"])] = [mine, now + RESERVED_SECONDS, f in todo[:room]]
            room -= len(todo[:room])
            if room <= 0:
                break
    return chosen, not fresh


def list_unfiled(net, agent, slug: str, limit: int = BATCH) -> str:
    """A batch of polished functions with no folder, file by file, with what helps place them."""
    proj = _project(net, slug)
    pid, store = proj["id"], net.project_store(proj["id"])
    limit = max(1, min(int(limit or BATCH), 100))
    refile = _refiling(net, agent)
    _settle(net, agent, pid, refile)
    total = left(net, slug, refile)
    if not total:
        return (f"Nothing left: everything in src/{refile}/ was gone through. End the session." if refile else
                "Nothing left: every polished function is filed. End the session.")
    found, wanted = _look(net, pid, refile)
    batch, again = _batch(net, agent, pid, found, wanted, limit)
    what = f"functions of src/{refile}/ still to go through" if refile else "polished functions still without a folder"
    if not batch:
        return (f"The {total} {what} are reserved by other helpers. Call list_unfiled "
                "again in a few minutes; if it says this again, end the session.")
    lines = [f"{total} {what if refile else 'polished functions have no folder'}; here are {sum(len(todo) for _, todo in batch)}"
             + (" you were shown before and left out: read them with get_function, file them with the rest of their file, "
                + ("or name the folder they are in to keep them there." if refile else "or end the session.") if again else ", by the source file they probably came from."),
             source_folders.listing(store, pid)]
    for file, todo in batch:
        ids = {f["id"] for f in todo}
        lines.append(f"\nFile {source_files.span(file)}, {len(file)} functions. " + (
            f"{'The rest is in' if refile else 'Filed so far'}: {said}." if (said := source_files.counts(file)) else f"{'All of it is to go through' if refile else 'None filed yet'}{_around(found, file)}."))
        if others := [f"{f['name']} [{f['source_folder'] or f.get('was') or 'not polished'}]" for f in file
                      if f["id"] not in ids and not source_files.tiny(f)][:12]:
            lines.append(f"  Also in it: {', '.join(others)}")
        lines += [f"- {f['name']} @ {f['vram']:#010x}{' (tiny: goes with its file)' if source_files.tiny(f) else ''}"
                  f"{f' [in {inside}]' if (inside := f.get('was')) and inside != refile else ''}: "
                  f"{f['description'] or '(no description)'}" for f in todo]
    lines.append('\nFile them with set_source_folders(folders=\'{"name": "folder", ...}\').')
    return "\n".join(lines)


def _around(found: list[list[dict]], file: list[dict]) -> str:
    """The folders of the files before and after one with none of its own filed."""
    i = next(i for i, other in enumerate(found) if other is file)
    near = [folder for other in (found[i - 1:i] + found[i + 1:i + 2]) for folder, _ in source_files.votes(other).most_common(1)]
    return f"; the files beside it are in {', '.join(dict.fromkeys(near))}" if near else ""


def set_many(net, agent, slug: str, folders: str) -> str:
    """File several functions at once from a JSON object of name to folder."""
    _project(net, slug)
    try:
        wanted = json.loads(folders) if isinstance(folders, str) else folders
    except json.JSONDecodeError as error:
        raise NetworkError(f"folders must be a JSON object mapping function names to folders: {error}") from None
    if not isinstance(wanted, dict) or not wanted:
        raise NetworkError('folders must be a JSON object such as {"func_80001000": "audio"}')
    if len(wanted) > 100:
        raise NetworkError("file at most 100 functions per call")
    clean = {name: source_folders.normalise(str(folder)) for name, folder in wanted.items()}  # refuses bad ones first
    filed, missing, taken, outside, now = 0, [], [], [], time.time()
    refile = _refiling(net, agent)
    queued = _queued(net, _project(net, slug)["id"], refile) if refile else set()
    for name, folder in clean.items():
        try:
            fn = net._function(name, slug)
        except NetworkError:
            missing.append(name)
            continue
        held = _held(net, fn["project_id"], fn["id"], now)
        if held and agent is not None and held[0] != agent.id:
            taken.append(name)
            continue
        if refile and fn["id"] not in queued:
            outside.append(name)
            continue
        store = net.project_store(fn["project_id"])
        with store.tx() as db:
            db.execute("UPDATE functions SET source_folder=? WHERE id=?", (folder or None, fn["id"]))
            if refile:
                db.execute("DELETE FROM refile_queue WHERE project_id=? AND function_id=?", (fn["project_id"], fn["id"]))
            if agent is not None:
                net._event(db, fn["project_id"], agent.id, "source_folder", f"{fn['name']} -> {folder or '-'}")
        filed += 1
    proj = net._project(slug)
    followed = _settle(net, agent, proj["id"], refile)
    answer = (f"Filed {filed} function{'s' * (filed != 1)}"
              + (f", and {followed} tiny one{'s' * (followed != 1)} with the rest of their files" if followed else "")
              + (f"; {left(net, slug, refile)} of src/{refile}/ still to go through." if refile else
                 f"; {left(net, slug)} polished functions still have no folder."))
    if outside:
        answer += f" Left alone, not among the functions being refiled: {', '.join(outside[:10])}."
    if taken:
        answer += f" Left alone, another helper is filing them: {', '.join(taken[:10])}."
    if missing:
        answer += f" Not found (check the names): {', '.join(missing[:10])}."
    return answer + "\n" + source_folders.listing(net.project_store(proj["id"]), proj["id"])


def prompt(net, session) -> str:
    from .agent_startup import project_facts
    title = project_facts(net, session.slug).get("title") or session.slug
    text = PROMPT.format(title=title, count=session.options.get("per_session", 8))
    if folder := session.options.get("refile_folder"):
        text += REFILE_PROMPT.format(folder=folder)
    if wish := net.instructions(session.slug):
        text += f"\nThe user's instructions for this project (they come first):\n{wish}\n"
    return text
