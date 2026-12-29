"""What the writer can draft before anybody kept a fact: a page for each main part of the game, and one on how they
fit together.

A game that agents matched and polished has hundreds of functions with real names and descriptions, sorted into folders
(source_folders.py), or into the source files of the public decomp it builds from. `parts` turns those into the few
parts a reader would name (audio, collision, the menus); the writer (docs_writer.py) reads each part's code and explains
it, then writes the overview, "How the game works", which links the parts' pages.

Few pages on purpose: a decomp that generated one page per source file had hundreds nobody could read. So only the
largest parts are drafted, and a crowded folder is split only while it holds much of the game.

Nothing is stored about what was drafted: a part is covered once one written page links enough of its functions, and
the overview once its page exists, so it holds on another computer and for pages the user wrote. A page the user deleted
still counts: they didn't want it.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import NamedTuple

from ..network import IN_BUILD
from . import sdk_functions, written_docs

OVERVIEW = "how-the-game-works"  # written_docs.slug_of(OVERVIEW_TITLE)
OVERVIEW_TITLE = "How the game works"
MAX_PARTS = 10  # pages one game is drafted with, the overview aside
MIN_PART = 8  # known functions, under which a part is a paragraph of the overview
MIN_KNOWN = 20  # known functions in the game, under which there is nothing to draft from
CROWDED = 0.25  # of the known functions: a folder with more is looked at by its subfolders
LINKS = 5  # functions of a part that a page about it links
SHOWN = 40  # functions of a part the writer is given; list_functions has the rest
NO_NAME = re.compile(r"(?:^|_)(?:0x)?[0-9A-Fa-f]{5,8}(?:_|$)")  # func_80012340, sub_8001234: an address is no name
# Folders of code the game didn't write, as decomps name them: the SDK page has it
LIBRARY = re.compile(r"(?:lib(?:ultra|c|gcc|m|mus|kmc|leo|nusys)?|libs|ultralib|ultra|nusys|n_?audio|sdk|gcc|asm)", re.IGNORECASE)
PREFIX = {"src", "source", "code", "asmus", "srcus"}  # the folder everything is in says nothing about a part


class Part(NamedTuple):
    name: str
    functions: list  # rows, by address
    need: int  # the links a page about it has
    page: str  # the written page that covers it, or ""


def _known(net, proj) -> list:
    """The game's own functions something is known about: a description or a real name."""
    rows = net.project_store(proj["id"]).all(
        "SELECT id, name, vram, status, unit, COALESCE(description,'') AS description, COALESCE(source_folder,'') AS source_folder "
        f"FROM functions WHERE project_id=? AND {IN_BUILD} AND COALESCE(description_source,'')<>? "
        "AND json_extract(COALESCE(meta,'{}'),'$.verified_assembly.name') IS NULL "
        "AND json_extract(COALESCE(meta,'{}'),'$.sdk_identity') IS NULL ORDER BY vram, name", proj["id"], sdk_functions.SOURCE)
    return [row for row in rows if row["description"] or not NO_NAME.search(row["name"])]


def _path(net, proj, row) -> tuple[str, ...]:
    """Where a function belongs: its source folder, or in a public decomp the file the decomp has it in."""
    said = row["source_folder"] or ("" if net.is_rom(proj) else row["unit"] or "")
    parts = [part for part in said.split("/") if part]
    while parts and parts[0].lower() in PREFIX:
        parts.pop(0)
    return tuple(parts)


def _grouped(net, proj, rows) -> dict[str, list]:
    """{part: its functions}: the top folders, a crowded one split into what is in it until none is."""
    groups: dict[tuple, list] = defaultdict(list)
    for row in rows:
        path = _path(net, proj, row)
        if path and not any(LIBRARY.fullmatch(part) for part in path):
            groups[path[:1]].append((path, row))
    whole = sum(len(found) for found in groups.values())
    while True:
        crowded = next((key for key, found in groups.items() if len(found) > whole * CROWDED
                        and len({path for path, _ in found}) > 1), None)  # (one file in it is no split)
        if crowded is None:
            break
        for path, row in groups.pop(crowded):
            # (what is straight in the folder keeps its name, with a "." so it isn't split again)
            key = path[:len(crowded) + 1] if len(path) > len(crowded) else (*crowded, ".")
            groups[key].append((path, row))
    return {"/".join(part for part in key if part != "."): [row for _, row in found] for key, found in groups.items()}


def _covering(net, proj) -> dict[int, set[int]]:
    """{written page: the functions it links}, the overview aside: it links every part and explains none."""
    store = net.project_store(proj["id"])
    if not written_docs._ready(store):
        return {}
    pages = defaultdict(set)
    for row in store.all("SELECT c.page_id, c.function_id FROM doc_cites c JOIN doc_pages p ON p.id=c.page_id "
                         "WHERE p.project_id=? AND p.slug<>? AND c.function_id IS NOT NULL", proj["id"], OVERVIEW):
        pages[row["page_id"]].add(row["function_id"])
    return pages


def parts(net, slug: str) -> list[Part]:
    """The game's main parts, largest first. Empty while too little is known to say what they are."""
    proj = net.project_row(slug, sync=False)
    rows = _known(net, proj)
    if len(rows) < MIN_KNOWN:
        return []
    groups = sorted(((name, found) for name, found in _grouped(net, proj, rows).items() if len(found) >= MIN_PART),
                    key=lambda group: (-len(group[1]), group[0]))[:MAX_PARTS]
    covering, store, out = _covering(net, proj), net.project_store(proj["id"]), []
    for name, found in groups:
        ids, need = {row["id"] for row in found}, min(LINKS, len(found))
        best = max(covering, key=lambda page: len(covering[page] & ids), default=None)
        page = ""
        if best is not None and len(covering[best] & ids) >= need:
            page = store.one("SELECT slug FROM doc_pages WHERE id=?", best)["slug"]
        out.append(Part(name, found, need, page))
    return out


def _has_overview(net, slug: str) -> bool:
    return bool(written_docs._pages(net, slug, "slug=?", OVERVIEW))


def left(net, slug: str, found: list[Part] | None = None) -> int:
    """The pages still to draft."""
    found = parts(net, slug) if found is None else found
    if not found and len(_known(net, net.project_row(slug, sync=False))) < MIN_KNOWN:
        return 0
    return sum(not part.page for part in found) + (not _has_overview(net, slug))


# ---------------------------------------------------------------------------------------------- what the writer reads

class _Calls:
    """Who calls whom, by function name. ROM projects store it; for a public decomp the writer reads the source."""

    def __init__(self, net, proj, known: list):
        self.calls, self.callers = {}, {}
        if not net.is_rom(proj):
            return
        rows = net.project_store(proj["id"]).all(f"SELECT name, vram FROM functions WHERE project_id=? AND {IN_BUILD}", proj["id"])
        at = Counter(row["vram"] for row in rows)
        # (two overlays at one address: the stored calls don't say which was meant)
        name = {row["vram"]: row["name"] for row in rows if at[row["vram"]] == 1}
        refs, wanted = net.xrefs(proj), {row["name"] for row in known}
        for ours, theirs in ((self.calls, refs["calls"]), (self.callers, refs["called_by"])):
            for address, others in theirs.items():
                if name.get(address) in wanted:
                    ours[name[address]] = {name[other] for other in others if other in name}


def _line(row, calls: _Calls) -> str:
    said = ["matched C" if row["status"] == "matched" else "not matched"]
    if callers := len(calls.callers.get(row["name"], ())):
        said.append(f"{callers} caller{'s' if callers != 1 else ''}")
    return f"- [[{row['name']}]] ({', '.join(said)})" + (f": {' '.join(row['description'].split())}" if row["description"] else "")


def _shown(rows, calls: _Calls) -> list[str]:
    """The functions that say most about a part: described ones, the most called first, in the game's own order."""
    best = sorted(rows, key=lambda r: (not r["description"], -len(calls.callers.get(r["name"], ())), r["vram"] or 0))[:SHOWN]
    chosen = {row["id"] for row in best}
    lines = [_line(row, calls) for row in rows if row["id"] in chosen]
    return lines + ([f"{len(rows) - len(lines)} more: list_functions and search_code find them."] if len(rows) > len(lines) else [])


def _between(part: Part, found: list[Part], known: dict[str, str], calls: _Calls) -> list[str]:
    """Which other parts call into this one, and which it calls."""
    out = []
    for title, side in (("Called from", calls.callers), ("Calls into", calls.calls)):
        others = Counter(known[name] for row in part.functions for name in side.get(row["name"], ())
                         if known.get(name, part.name) != part.name)
        if others:
            out.append(f"{title}: " + ", ".join(f"{name} ({n})" for name, n in others.most_common(6)))
    return out


def _state(part: Part) -> str:
    matched = sum(row["status"] == "matched" for row in part.functions)
    return (f"- {part.name}: {len(part.functions)} known functions, {matched} matched, "
            + (f"on page {part.page}" if part.page else "no page yet"))


def next_part(net, slug: str) -> str:
    """The `parts_to_write` tool: the game's parts, and what is known about the next one without a page. The overview
    comes last, when there are pages for it to link."""
    found = parts(net, slug)
    if not left(net, slug, found):
        return "Every part has its page, and the overview is written. Nothing left to draft."
    proj = net.project_row(slug, sync=False)
    known = {row["name"]: part.name for part in found for row in part.functions}
    lines = ["The game's main parts, from the folders its known functions are in:", *map(_state, found), ""]
    part = next((part for part in found if not part.page), None)
    rows = part.functions if part else _known(net, proj)
    calls = _Calls(net, proj, rows)
    if part is not None:
        lines += [f"Next: a page on {part.name}. It covers the part once it links at least {part.need} of its functions. If "
                  "the folder holds several unrelated things, explain the main one and say what else is there; if it "
                  "belongs with a part that has a page, extend that page instead. Title the page by what the part does in the game.",
                  *_between(part, found, known, calls), "What is known about it:", *_shown(part.functions, calls)]
    else:
        # What drives the game calls into many of its parts: the main loop, a state's update, the boot
        reach = {name: len({known[other] for other in others if other in known}) for name, others in calls.calls.items()}
        drivers = sorted((row for row in rows if reach.get(row["name"], 0) > 2), key=lambda row: -reach[row["name"]])[:15]
        lines += [f'Next, and last: the overview. write_doc(title="{OVERVIEW_TITLE}", topic="mechanics", ...): what the game '
                  "does from power-on to a running level, what one frame does and in which order, the states it moves "
                  "between, and what each part is for, linking the parts' pages. Give it diagrams: a flowchart from "
                  "power-on to the main loop and through one frame, a stateDiagram-v2 of the game's states, and a "
                  "flowchart of the parts and what they pass each other.",
                  *(["Functions that call into the most parts, a good place to find the main loop:",
                     *(f"{_line(row, calls)} [{reach[row['name']]} parts]" for row in drivers)] if drivers else
                    ["Find the entry point and the main loop first: list_functions, search_code and read_file."]),
                  "The most used functions:", *_shown(rows, calls)]
    if not calls.calls and not net.is_rom(proj):
        lines.append("Who calls what isn't recorded for a project like this one: read the source files.")
    return "\n".join(lines)
