"""The source files a ROM project's functions probably came from, as evidence for filing them (app/source_folders.py).

A linker pads each object file to 16 bytes, so a gap that ends on that boundary is where one file ended
(rom/project_layout.guess_units). In Aero Fighters Assault all 237 small gaps do. Filing ignored them: helpers went by
names alone, and one stage's file was spread over five folders, its empty callbacks all in `object`. Files with no
padding between them can't be told apart, so a guessed file may hold several.
"""
from __future__ import annotations

from collections import Counter

from ..network import IN_BUILD

TINY = 6      # instructions: an empty callback, a getter, a setter. Its name says nothing about where it belongs
CLEAR = 0.75  # of a file's filed functions in one folder, for another to be filed there without being asked about
FILED = "Source folder: "
VOTES = 3     # filed functions needed for that


def tiny(fn) -> bool:
    return 0 < (fn["n_insns"] or 0) <= TINY


def files(net, pid) -> list[list[dict]]:
    """The project's functions as guessed files, each in address order; functions with no address are in none."""
    from ..rom.project_layout import function_alignment, guess_units
    rows = [dict(r) for r in net.project_store(pid).all(
        "SELECT id, name, vram, size, n_insns, unit, status, readable, description, source_folder FROM functions "
        f"WHERE project_id=? AND vram IS NOT NULL AND {IN_BUILD} ORDER BY vram, id", pid)]
    align = function_alignment([r["vram"] for r in rows])
    segments: dict[str, list[dict]] = {}
    last = next((r["unit"] or "main" for r in rows if not (r["unit"] or "").startswith("local_source_")), "main")
    for r in rows:
        # a function whose header was edited locally has a unit of its own (source_preparation), inside its segment
        own = (r["unit"] or "").startswith("local_source_")
        segment = last if own else r["unit"] or "main"
        if not own:
            last = segment
        segments.setdefault(segment, []).append(r)
    out = []
    for segment, fns in segments.items():  # one at a time: overlays share addresses
        by_name = {f["name"]: f for f in fns}
        # Not the compiler ranges: many are one function's own profile, which says nothing about files.
        units = guess_units([{"name": f["name"], "vram": f["vram"], "size": f["size"] or 0, "segment": segment,
                              "status": f["status"]} for f in fns], align=align)
        out += [[by_name[name] for name in u["functions"]] for u in units]
    return sorted(out, key=lambda file: file[0]["vram"])


def file_of(found: list[list[dict]], function_id: int) -> list[dict]:
    return next((file for file in found if any(f["id"] == function_id for f in file)), [])


def votes(file: list[dict], besides: int | None = None) -> Counter:
    """The folders the file's functions are in. Tiny ones count only when nothing else is filed."""
    filed = [f for f in file if f["source_folder"] and f["id"] != besides]
    return Counter(f["source_folder"] for f in [f for f in filed if not tiny(f)] or filed)


def clear_folder(file: list[dict], besides: int | None = None) -> str:
    """The folder nearly all of the file is in, or ''."""
    counted = votes(file, besides)
    folder, n = counted.most_common(1)[0] if counted else ("", 0)
    return folder if n >= VOTES and n >= CLEAR * sum(counted.values()) else ""


def folder_for(file: list[dict], fn: dict) -> str:
    """Where a function goes without anyone being asked: the file's clear folder, and for a tiny one the folder most
    of the file is in (the nearest function's, of those with as many). '' when the file doesn't say."""
    if clear := clear_folder(file, fn["id"]):
        return clear
    if not tiny(fn) or not (counted := votes(file, fn["id"])):
        return ""
    top = max(counted.values())
    tied = [f for f in file if f["id"] != fn["id"] and counted.get(f["source_folder"]) == top]
    return min(tied, key=lambda f: abs(f["vram"] - fn["vram"]))["source_folder"]


def counts(file: list[dict]) -> str:
    return ", ".join(f"{folder} ({n})" for folder, n in
                     Counter(f["source_folder"] for f in file if f["source_folder"]).most_common(6))


def span(file: list[dict]) -> str:
    return f"{file[0]['vram']:#010x}-{file[-1]['vram'] + (file[-1]['size'] or 0):#010x}"


def brief(net, fn) -> str:
    """A polishing brief's line on the file the function probably came from."""
    file = file_of(files(net, fn["project_id"]), fn["id"])
    if len(file) < 2:
        return ""
    others = [f["name"] for f in file if f["id"] != fn["id"] and not tiny(f)][:8]
    return (f"  Its source file was probably {span(file)} ({len(file)} functions"
            + (f": {', '.join(others)}" if others else "") + ")"
            + (f", filed so far in {said}" if (said := counts(file)) else "") + ".\n")


def file_polished(net, pid, function_id: int) -> str:
    """File a function just polished with the rest of its source file, when the file says where; one that has a folder
    keeps it. The answer's line, which starts with FILED."""
    store = net.project_store(pid)
    row = store.one("SELECT source_folder FROM functions WHERE id=?", function_id)
    if row is None:
        return ""
    if row["source_folder"]:
        return f"{FILED}src/{row['source_folder']}/."
    file = file_of(files(net, pid), function_id)
    fn = next((f for f in file if f["id"] == function_id), None)
    if fn is not None and (folder := folder_for(file, fn)):
        with store.tx() as db:
            db.execute("UPDATE functions SET source_folder=? WHERE id=? AND source_folder IS NULL", (folder, function_id))
        return f"{FILED}src/{folder}/, with the rest of its source file; set_source_folder moves it if that's wrong."
    return f"{FILED}none yet. Call set_source_folder for it before the next function" + (
        f" (its file's others: {said})." if (said := counts(file)) else ".")

