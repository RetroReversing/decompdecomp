"""The functions an import would list today that a project made before doesn't, on a console with no splat
configuration to search (`Console.unlisted_functions`: the GBA). A splat console's search is `missed_functions`
(engine/editing.py), which has segments to write too.

Two uses. Check again names them, so a user learns of them; it adds nothing, since a function list is the user's work
as much as a match is. "Add missed functions" (Code coverage review) adds the ones no function of the project touches:
existing functions, their source, matches and boundaries are never changed. What the same search says about an
existing function's own end is only listed, for the user to split or join."""

from __future__ import annotations

import hashlib
from pathlib import Path

from .. import consoles
from ..network import IN_BUILD, NetworkError
from . import recompile_review

NAMED = 8  # functions Check again names before "and N more"


class _Plain:
    """A job's log around a function that only takes lines."""

    def __init__(self, line):
        self._line = line

    def __call__(self, line):
        self._line(line)

    def progress(self, value):
        pass

    def check_cancel(self):
        pass


def supported(console) -> bool:
    return type(console).unlisted_functions is not consoles.Console.unlisted_functions


def look(net, proj, log) -> dict:
    """{"found": entries that can be added, "review": what crosses an existing function, "image", "sha1"}. Reads
    only."""
    console = net.console(proj)
    cfg = net.cfg(proj)
    image = (Path(proj["root"]) / cfg["rom"]["file"]).read_bytes()
    sha1 = hashlib.sha1(image).hexdigest()
    expected = cfg["rom"].get("analysis_sha1") or cfg["rom"].get("sha1")
    if expected and sha1 != expected:
        raise NetworkError("The project's ROM isn't the one it was imported from. Restore the original before looking "
                           "for missed functions.")
    # (a gone row is a piece joined to its function: its bytes are that function's, but its name and work stay)
    rows = [dict(r) for r in net.project_store(proj["id"]).all(
        f"SELECT name, vram, rom_offset, size, status, meta, asm, {IN_BUILD} AS in_build FROM functions "
        "WHERE project_id=? AND rom_offset IS NOT NULL AND vram IS NOT NULL AND size>0 ORDER BY vram", proj["id"])]
    listed = [r for r in rows if r["in_build"]]
    result = console.unlisted_functions(image, listed, getattr(log, "check_cancel", lambda: None))
    found, review = [], []
    for entry in result["found"]:
        lo, hi = entry["vram"], entry["vram"] + entry["size"]
        across = next((r for r in rows if r["vram"] < hi and lo < r["vram"] + r["size"]), None)
        if across is None:
            found.append(entry)
        else:
            # (a split only where one is possible: not of a matched function, a joined piece, or before its start)
            splits = across["status"] != "matched" and across["in_build"] and across["vram"] < lo
            review.append({"function": across["name"], "at": lo, **({"fix": "split"} if splits else {}),
                           "what": f"another function starts at 0x{lo:08X}, inside this one" if across["vram"] < lo else
                                   f"a function that starts at 0x{lo:08X} runs into this one"})
    names = {r["vram"]: r for r in listed}
    for start, end in sorted(result["ends"].items()):
        row = names[start]
        if row["status"] == "matched" or end <= start + row["size"]:
            continue  # (matched: its extent is proven; a shorter end: its own data or padding)
        # (moving it over another listed function would be a join, which the user makes)
        free = not any(start < r["vram"] < end for r in rows)
        review.append({"function": row["name"], "at": end, **({"fix": "end"} if free else {}),
                       "what": f"its code and data end at 0x{end:08X}, not at 0x{start + row['size']:08X}"})
    for start in sorted(result["inside"]):
        review.append({"function": names[start]["name"], "at": start, "what": "starts inside another function"})
    for start in sorted(result["data"]):
        review.append({"function": names[start]["name"], "at": start,
                       "what": "stands in data: nothing leads to it and it doesn't read as code"})
    return {"found": found, "review": review, "image": image, "sha1": sha1}


def add(net, slug: str, log) -> dict:
    """Add every one that touches no function of the project. {"added": [{name, vram, size}], "review", "message"}."""
    if net._link(slug) is not None or slug in net.rooms:
        raise NetworkError("leave the shared room before adding functions: the host's project decides them")
    if not hasattr(log, "check_cancel"):  # (a caller with no job: a restored save, a script)
        log = _Plain(log)
    progress = log.progress
    lock = net.progress._project_lock(slug)
    progress({"phase": "Waiting for the project's functions"})
    while not lock.acquire(timeout=.25):
        log.check_cancel()
    try:
        proj = net.project_row(slug, sync=False)
        progress({"phase": "Following the game's code"})
        seen = look(net, proj, log)
        sizes = {entry["vram"]: entry["size"] for entry in seen["found"]}
        added = recompile_review.publish(
            net, proj, {"found": seen["found"], "image_sha1": seen["sha1"]}, list(sizes), seen["image"], seen["sha1"],
            log, event="found {n} missed functions: {names}") if sizes else []
    finally:
        lock.release()
    if added:
        net.progress.sync(slug, force=True)
    for item in seen["review"]:
        log(f"to review: {item['function']}: {item['what']}")
    added = [{**fn, "size": sizes[fn["vram"]]} for fn in added]
    said = (f"Added {_functions(len(added))} the import had left out ({sum(f['size'] for f in added) / 1024:.1f} KB)."
            if added else "No functions were added: this search finds none the project doesn't have.")
    if seen["review"]:
        said += f" {len(seen['review'])} existing boundaries may be wrong; nothing was changed there."
    log(said)
    return {"added": added, "review": seen["review"], "message": said}


def said(net, proj, log) -> str | None:
    """Check again's sentence, or None when the project has them all."""
    if not supported(net.console(proj)):
        return None
    try:
        seen = look(net, proj, log)
    except (OSError, NetworkError) as e:  # (the rest of Check again doesn't need the ROM)
        log(f"missed functions were not looked for: {e}")
        return None
    out = []
    if found := seen["found"]:
        names = ", ".join(entry["name"] for entry in found[:NAMED])
        more = f" and {len(found) - NAMED} more" if len(found) > NAMED else ""
        out.append(f"{_functions(len(found))} an import would find today {'is' if len(found) == 1 else 'are'} missing "
                   f"here ({names}{more}): Add missed functions, under Code coverage review, adds them")
    if n := len(seen["review"]):
        out.append(f"{n} function boundar{'y' if n == 1 else 'ies'} may be wrong: Add missed functions lists them")
    return "; ".join(out) or None


def _functions(n: int) -> str:
    return f"{n} function{'' if n == 1 else 's'}"
