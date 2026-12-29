"""The Docs tab's generated pages: what the project already knows about its game, put together to be read.

The compiler map, library detection, the ROM scan, the recovered classes and structs and the reasons code was set
aside each answer agents one question at a time. Someone who wants to know how the game is made needs them side by
side, with links to the functions they rest on. Nothing here is written by hand or by an agent (written_docs.py has those
pages), and nothing is analysed for it: a page is built when somebody opens it, from what other parts recorded, so it can't go out of date
on its own and an idle project costs nothing.

A page is sections of typed columns and rows (`_section`), which js/docs.js draws the same way for every page. A page
whose source a console or project doesn't have says why (`unavailable`) instead of being left out.

`documented_in` is the way back: the pages a function appears on, for its drawer. It reads only the function's own row
and pages that were already built, never builds one: the drawer opens far too often to pay for a scan of the game.
"""

from __future__ import annotations

import json
import re
import threading
import time
from collections import Counter, defaultdict

from .. import classes, consoles, structs
from ..network import IN_BUILD, NetworkError, set_aside
from ..project import compiler_for
from . import (
    doc_facts,
    docs_outline,
    docs_subjects,
    repository_docs,
    sdk_functions,
    third_party,
    view_cache,
    written_docs,
)

MAX_STRUCTS = 400  # the most used layouts are the game's own types; past this they are two-field guesses
MIN_STRUCT_FIELDS = 2  # one field seen says a pointer is read, not what the struct is
FRESH_SECONDS = 20  # how long an answer stands before opening the page builds it again
NOT_FILED = "Not in a folder yet"
# What tells one asset of a format from the next in its label: "CI8 16×104 texture", "libmus sample 12", "RGBA tile bank (4 images)".
# One tennis game's 8 formats were 211 rows with it
ONE_OF_MANY = re.compile(r"\s+(?:\d+(?:×\d+)?|\(\d+ images?\))(?=\s|$)")


def _section(title: str, about: str, columns: list[tuple[str, str, str]], rows: list[dict], *, sort: str = "",
             empty: str = "", more: str = "") -> dict:
    """`columns`: (key, heading, kind). Kinds js/docs.js knows: text, num, bytes, addr, code, fn (a function's name)
    fns (a list of function names, shown as a count that opens them), page (a title that opens the row's `page`)
    and detail (a name that opens the row's `c`). `sort`: the column sorted by at first,
    highest first with a leading "-". `more`: what was left out, when something was."""
    return {"title": title, "about": about, "columns": [list(c) for c in columns], "rows": rows, "sort": sort,
            "empty": empty, "more": more}


class Unavailable(Exception):
    """The project or its console has no source for a page: the sentence says why, `tab` where that can be changed."""

    def __init__(self, why: str, tab: str = ""):
        super().__init__(why)
        self.tab = tab


def _rows(net, proj, columns: str, where: str = "1") -> list:
    return net.project_store(proj["id"]).all(
        f"SELECT {columns} FROM functions WHERE project_id=? AND {IN_BUILD} AND {where} ORDER BY vram, name", proj["id"])


def _meta(row) -> dict:
    return json.loads(row["meta"] or "{}")


# ---------------------------------------------------------------------------------------------- compilers

def _compilers(net, proj) -> list[dict]:
    slug = proj["slug"]
    if net.is_rom(proj):
        return _rom_compilers(net, proj)
    if not net.filecompilers.applies(slug):
        raise Unavailable("This project's own build files choose its compilers, and decompdecomp doesn't read them "
                          "for this kind of project yet.")
    by_file = net.filecompilers._rows_by_file(proj)
    used: dict[str, dict] = {}
    files = []
    for start, _end, source, compiler in net.filecompilers._files(slug):
        name = consoles.compiler_name(compiler)
        functions = by_file.get(source, [])
        matched = sum(r["status"] == "matched" for r in functions)
        files.append({"file": source, "address": start, "compiler": name, "matched": matched,
                      "functions": [r["name"] for r in functions]})
        entry = used.setdefault(compiler, {"compiler": name, "files": 0, "matched": 0, "functions": []})
        entry["files"] += 1
        entry["matched"] += matched
        entry["functions"] += [r["name"] for r in functions]
    return [
        _section("Compilers used", "Which compiler builds the game's source files. Functions already matched are the "
                 "evidence: their C gives the game's exact bytes with it.",
                 [("compiler", "Compiler", "text"), ("files", "Files", "num"), ("functions", "Functions", "fns"),
                  ("matched", "Matched", "num")], list(used.values()), sort="-functions"),
        _section("By source file", "The compiler each file is built with.",
                 [("address", "Address", "addr"), ("file", "File", "code"), ("compiler", "Compiler", "text"),
                  ("functions", "Functions", "fns"), ("matched", "Matched", "num")], files, sort="address"),
    ]


def _rom_compilers(net, proj) -> list[dict]:
    cfg = net.cfg(proj)
    if not cfg.get("compiler"):
        raise Unavailable("No compiler has been chosen for this project yet.", "settings")
    used: dict[tuple, dict] = {}
    for r in _rows(net, proj, "name, vram, rom_offset, status"):
        chosen = compiler_for(cfg, r["vram"], r)
        key = chosen["toolchain"], tuple(chosen["flags"])
        entry = used.setdefault(key, {"compiler": consoles.compiler_name(key[0]), "flags": " ".join(key[1]),
                                      "matched": 0, "functions": []})
        entry["functions"].append(r["name"])
        entry["matched"] += r["status"] == "matched"
    sections = [_section(
        "Compilers used", "The compiler and flags each function is built with today. Matched functions are the "
        "evidence: their C gives the game's exact bytes with these settings. Without a match, it is still a setting.",
        [("compiler", "Compiler", "text"), ("flags", "Flags", "code"), ("functions", "Functions", "fns"),
         ("matched", "Matched", "num")], list(used.values()), sort="-functions")]
    found = net.compiler_map(proj)
    if found is not None and found.never:
        sections.append(_section(
            "Habits that rule a compiler out", "What this game's code never shows where a compiler is known to have "
            "built it: code that does show it was built by something else.",
            [("compiler", "Compiler", "text"), ("habits", "Never seen", "text")],
            [{"compiler": f"{consoles.compiler_name(toolchain)} {small_data}".strip(), "habits": ", ".join(sorted(habits))}
             for (toolchain, small_data), habits in found.never.items()], sort="compiler"))
    return sections


# ---------------------------------------------------------------------------------------------- SDK and libraries

def _sdk_of(row, meta: dict | None = None) -> dict | None:
    """What says a function is the platform's SDK or a library, from its own row, or None."""
    meta = _meta(row) if meta is None else meta
    proof = meta.get("verified_assembly") or {}
    identity = meta.get("sdk_identity")
    if isinstance(identity, dict):
        identity = " / ".join(map(str, identity.get("names") or ()))
    # a function the SDK catalog described is the SDK's by its name alone (sdk_functions.apply_project)
    by_name = row["name"] if row["description_source"] == sdk_functions.SOURCE else None
    name = proof.get("name") or identity or by_name
    if not name:
        return None
    return {"name": row["name"], "sdk": str(name),
            "library": str(proof.get("third_party") or proof.get("corpus") or "SDK").removeprefix("built in / "),
            "version": str(proof.get("variant") or ""),
            "evidence": "Exact bytes" if proof.get("verified") else "Library detection" if identity else "Its name"}


def _sdk(net, proj) -> list[dict]:
    rows, libraries, catalog = [], {}, sdk_functions.load_catalog(net.console(proj))
    for r in _rows(net, proj, "name, vram, status, size, meta, description, description_source",
                   "(meta LIKE '%verified_assembly%' OR meta LIKE '%sdk_identity%' OR description_source='sdk')"):
        found = _sdk_of(r)
        if not found:
            continue
        if found["evidence"] == "Its name" and (entry := sdk_functions.lookup(catalog, r["name"])):
            found["library"] = entry.library
        rows.append(found | {"address": r["vram"], "about": r["description"] or ""})
        library = libraries.setdefault((found["library"], found["version"]), {
            "library": found["library"], "version": found["version"], "size": 0, "functions": []})
        library["size"] += r["size"] or 0
        library["functions"].append(r["name"])
    named = [{"library": third_party.title(entry), "maker": entry["maker"], "kind": entry["kind"],
              "evidence": third_party.evidence(entry)}
             for entry in (net.cfg(proj).get(third_party.KEY) or {}).get("found", ())]
    return [
        _section("Libraries by their code", "Code that came with the console's SDK or another library, not written "
                 "for this game.",
                 [("library", "Library", "text"), ("version", "Version", "text"), ("functions", "Functions", "fns"),
                  ("size", "Code", "bytes")], list(libraries.values()), sort="-functions",
                 empty="No SDK or library function has been recognised yet."),
        _section("Libraries that name themselves", "Found by the version or copyright line they leave in the game. "
                 "That proves the library is linked, not which functions are its.",
                 [("library", "Library", "text"), ("maker", "Maker", "text"), ("kind", "What it is", "text"),
                  ("evidence", "Evidence", "text")], named, sort="library", empty="None recognised."),
        _section("Library functions", "",
                 [("address", "Address", "addr"), ("name", "Function", "fn"), ("sdk", "SDK name", "code"),
                  ("library", "Library", "text"), ("about", "What it does", "text"),
                  ("evidence", "Recognised by", "text")], rows, sort="address",
                 empty="No SDK or library function has been recognised yet."),
    ]


# ---------------------------------------------------------------------------------------------- layout

def _layout(net, proj) -> list[dict]:
    segments = net.cfg(proj).get("segments") or []
    functions = _rows(net, proj, "name, vram, rom_offset, unit, size, status")
    if segments:
        by_segment = defaultdict(list)
        spans = sorted((s["rom_start"], s["rom_end"], i) for i, s in enumerate(segments))
        at = 0
        for r in sorted((r for r in functions if r["rom_offset"] is not None), key=lambda r: r["rom_offset"]):
            while at < len(spans) and spans[at][1] <= r["rom_offset"]:
                at += 1
            if at < len(spans) and spans[at][0] <= r["rom_offset"]:
                by_segment[spans[at][2]].append(r)
        rows = [{"name": s.get("name") or "", "rom": s["rom_start"], "address": s["vram"],
                 "size": s["rom_end"] - s["rom_start"], "slot": s.get("exclusive_ram_id") or "",
                 "functions": [r["name"] for r in by_segment[i]],
                 "matched": sum(r["status"] == "matched" for r in by_segment[i])} for i, s in enumerate(segments)]
        return [_section(
            "Code segments", "The parts of the game file that hold code, and where each is loaded in memory. Segments "
            "that share an overlay slot take turns at the same addresses.",
            [("name", "Segment", "code"), ("rom", "In the file", "addr"), ("address", "In memory", "addr"),
             ("size", "Size", "bytes"), ("slot", "Overlay slot", "code"), ("functions", "Functions", "fns"),
             ("matched", "Matched", "num")], rows, sort="rom")]
    units: dict[str, dict] = {}
    for r in functions:
        unit = units.setdefault(r["unit"] or "", {"name": r["unit"] or "", "size": 0, "matched": 0, "functions": []})
        unit["size"] += r["size"] or 0
        unit["matched"] += r["status"] == "matched"
        unit["functions"].append(r["name"])
    return [_section("Source units", "The project's own division of the game: one unit for each file it builds.",
                     [("name", "Unit", "code"), ("size", "Code", "bytes"), ("functions", "Functions", "fns"),
                      ("matched", "Matched", "num")], list(units.values()), sort="-size",
                     empty="No functions have been listed for this project yet.")]


# ---------------------------------------------------------------------------------------------- formats and assets

def _assets(net, proj) -> list[dict]:
    from . import rom_explorer
    if rom_explorer._source(net, proj) is None:
        raise Unavailable("ROM Explorer can't read this project's game image, so its assets haven't been looked at.")
    state = rom_explorer._read(net, proj)
    report = state["report"]
    if not report:
        raise Unavailable("The game file hasn't been scanned yet. Scan it in ROM Explorer, then come back.", "rom")
    kinds: dict[str, dict] = {}
    formats: dict[tuple, dict] = {}
    for region in report["regions"]:
        kind = (state["annotations"].get(region["id"]) or {}).get("kind") or region["kind"]
        users = {ref["function"] for ref in region["references"]}
        entry = kinds.setdefault(kind, {"kind": kind, "regions": 0, "size": 0, "users": set()})
        entry["regions"] += 1
        entry["size"] += region["size"]
        entry["users"] |= users
        asset = region.get("detected_asset")
        if asset:
            key = ONE_OF_MANY.sub("", asset.get("label") or "") or asset.get("kind") or kind, asset.get("confidence") or ""
            known = formats.setdefault(key, {"format": key[0], "confidence": key[1], "kind": asset.get("kind") or kind,
                                             "count": 0, "size": 0, "first": region["start"], "users": set()})
            known["count"] += 1
            known["size"] += asset.get("size") or region["size"]
            known["users"] |= users | {ref["function"] for ref in asset.get("loader_refs", [])}
    for entry in (*kinds.values(), *formats.values()):
        entry["users"] = sorted(entry["users"])
    return [
        _section("Recognised formats", "Assets whose format was recognised in the game file. A tentative one looks "
                 "right but nothing in the game's code confirms it yet.",
                 [("format", "Format", "text"), ("kind", "Kind", "text"), ("count", "Found", "num"),
                  ("size", "Size", "bytes"), ("confidence", "Confidence", "text"), ("first", "First at", "addr"),
                  ("users", "Used by", "fns")], list(formats.values()), sort="-size",
                 empty="No asset format was recognised in the last scan."),
        _section("What the file is made of", "Every byte of the game file by what it holds, unknown parts included.",
                 [("kind", "Contents", "text"), ("regions", "Regions", "num"), ("size", "Size", "bytes"),
                  ("users", "Used by", "fns")], list(kinds.values()), sort="-size"),
    ]


# ---------------------------------------------------------------------------------------------- types

def _recovered(net, proj):
    """(classes, their labels, structs, their labels), each None where nothing reads them for this processor."""
    if net.is_rom(proj):
        found, layouts = net.classes(proj), net.structs(proj)
        return (found, lambda a: net._class_label(proj, found, a), layouts,
                lambda a: layouts._rom_labels.get(a) or net.symbols(proj["id"]).label(a))
    _, fp, cfg = net.forks.get(proj["slug"])
    found, layouts = net.forks._classes(fp, cfg), net.forks._structs(fp, cfg)
    return (found, found and net.forks._class_label(found), layouts, layouts and net.forks._struct_label(layouts))


def _types(net, proj) -> list[dict]:
    try:
        found, class_label, layouts, struct_label = _recovered(net, proj)
    except FileNotFoundError as missing:
        raise Unavailable(f"The game file this page is read from is missing: {missing.filename}") from missing
    if found is None and layouts is None:
        raise Unavailable(f"Classes and struct layouts aren't read from {net.console(proj).name} code yet"
                          + ("." if net.is_rom(proj) else " in a project that builds from its own source files."))
    # a label may be an address nobody listed as a function: only real ones are links
    known = {r["name"] for r in _rows(net, proj, "name")}
    sections = []
    if found is not None:
        rows = []
        for cls in found.by_vtable.values():
            methods = [class_label(a) for a in dict.fromkeys([*sorted(cls.ctors), *cls.slots])]
            base = class_label(cls.parent) if cls.parent is not None else cls.bases[0] if cls.bases else ""
            rows.append({"name": found.names.get(cls.vtable) or class_label(cls.vtable), "address": cls.vtable,
                         "base": base, "virtuals": len(cls.slots), "fields": len(cls.fields),
                         "size": cls.size_seen(), "functions": [m for m in methods if m in known],
                         "c": classes.describe(cls, found, class_label)})
        sections.append(_section(
            "C++ classes", f"Found from {found.found_from}. The size is the least it can be: the last field seen used.",
            [("name", "Class", "detail"), ("address", "Virtual table", "addr"), ("base", "Base class", "code"),
             ("virtuals", "Virtual functions", "num"), ("fields", "Fields seen", "num"), ("size", "At least", "bytes"),
             ("functions", "Methods", "fns")], rows, sort="-virtuals", empty="No C++ classes found in this game."))
    if layouts is not None:
        seen = [lay for lay in map(layouts.layout, layouts.types()) if len(lay.fields) >= MIN_STRUCT_FIELDS]
        seen.sort(key=lambda lay: (-len(lay.functions), -len(lay.fields), lay.root))
        rows = []
        for lay in seen[:MAX_STRUCTS]:
            name = layouts.name(lay.root, struct_label)
            users = [struct_label(a) for a in sorted(lay.functions)]
            rows.append({"name": name, "fields": len(lay.fields), "size": lay.size_seen(),
                         "disputed": sum(bool(f.others) for f in lay.fields),
                         "functions": [u for u in users if u in known],
                         "c": structs.c_text(lay, name, lambda t: layouts.name(t, struct_label))})
        sections.append(_section(
            "Struct layouts", "Guessed from the loads and stores the game makes through pointers. Fields read in two "
            "ways are a union, a copy, or two structs taken for one.",
            [("name", "Layout", "detail"), ("fields", "Fields", "num"), ("size", "At least", "bytes"),
             ("disputed", "Read in two ways", "num"), ("functions", "Used by", "fns")], rows, sort="-functions",
            empty="No struct layout found yet.",
            more=f"The {MAX_STRUCTS} most used of {len(seen):,} layouts." if len(seen) > MAX_STRUCTS else ""))
    return sections


# ---------------------------------------------------------------------------------------------- assembly

def _assembly_of(row, meta: dict | None = None) -> dict | None:
    """Why a function isn't matched in C, when it's the game's own code, or None."""
    meta = _meta(row) if meta is None else meta
    if _sdk_of(row, meta):
        return None
    if why := set_aside(row).get("set_aside"):
        return {"why": str(why), "by": "Agents agreed" if "not_c" in meta else "Its instructions or the project's files"}
    return None


def _assembly(net, proj) -> list[dict]:
    rows, reasons = [], defaultdict(list)
    for r in _rows(net, proj, "name, vram, size, status, meta, description_source",
                   "(status='asm' OR aside_mark IS NOT NULL)"):
        if found := _assembly_of(r):
            rows.append(found | {"name": r["name"], "address": r["vram"], "size": r["size"] or 0})
            reasons[found["why"]].append(r["name"])
    inline = [{"name": r["name"], "address": r["vram"], "size": r["size"] or 0, "lines": r["inline_asm"]}
              for r in _rows(net, proj, "name, vram, size, inline_asm", "status='matched' AND inline_asm>0")]
    return [
        _section("Reasons", "Code of the game itself that no C is expected to give. SDK routines are on their own page.",
                 [("why", "Why", "text"), ("functions", "Functions", "fns")],
                 [{"why": why, "functions": names} for why, names in reasons.items()], sort="-functions",
                 empty="Nothing of the game's own code is set aside."),
        _section("Functions set aside", "",
                 [("address", "Address", "addr"), ("name", "Function", "fn"), ("size", "Size", "bytes"),
                  ("why", "Why", "text"), ("by", "Decided by", "text")], rows, sort="address",
                 empty="Nothing of the game's own code is set aside."),
        _section("Matched with inline assembly", "C except for a few instructions no C gives.",
                 [("address", "Address", "addr"), ("name", "Function", "fn"), ("size", "Size", "bytes"),
                  ("lines", "Assembly instructions", "num")], inline, sort="address", empty="None."),
    ]


# ---------------------------------------------------------------------------------------------- described code

def _code(net, proj) -> list[dict]:
    rows, folders = [], defaultdict(list)
    for r in _rows(net, proj, "name, vram, status, description, description_source, source_folder, meta",
                   "COALESCE(description,'')<>''"):
        if _sdk_of(r):
            continue  # what the SDK's functions do is on the SDK page
        folder = r["source_folder"] or NOT_FILED
        rows.append({"name": r["name"], "address": r["vram"], "folder": folder, "about": r["description"],
                     "evidence": "Matched C" if r["status"] == "matched" else "Not matched yet"})
        folders[folder].append(r["name"])
    return [
        _section("Parts of the game", "The folders the game's functions have been sorted into, with the ones that "
                 "have a description.", [("folder", "Part", "code"), ("functions", "Described functions", "fns")],
                 [{"folder": k, "functions": v} for k, v in folders.items()], sort="-functions",
                 empty="No function has a description yet. Polishing agents write one for each function they finish."),
        _section("What the functions do", "Written by agents who read the code. One based on matched C describes code "
                 "known to be the game's; the others can still change.",
                 [("address", "Address", "addr"), ("name", "Function", "fn"), ("about", "What it does", "text"),
                  ("folder", "Part", "code"), ("evidence", "Based on", "text")], rows, sort="address",
                 empty="No function has a description yet. Polishing agents write one for each function they finish."),
    ]


# (id, title, what it answers, how it's built), in the order the tab lists them
SUBJECTS = {s.id: s for s in (docs_subjects.AUDIO, docs_subjects.GRAPHICS, docs_subjects.COLLISION)}
PAGES = {
    "code": ("How the code works", "What the game's functions do, by the part of the game they belong to.", _code),
    # Every game has these three, so they are there even before anything is known (docs_subjects.py)
    **{s.id: (s.title, s.about, lambda net, proj, s=s: docs_subjects.build(net, proj, s)) for s in SUBJECTS.values()},
    "compilers": ("Compilers", "What the game was compiled with, and how that is known.", _compilers),
    "sdk": ("SDK and libraries", "The code this game didn't write itself.", _sdk),
    "layout": ("Layout", "How the game's code is divided and where it goes in memory.", _layout),
    "assets": ("Formats and assets", "What the game file holds besides code.", _assets),
    "types": ("Types", "The classes and structs the game's code works on.", _types),
    "assembly": ("Assembly", "What wasn't written in C, and why it's thought so.", _assembly),
}


def listing(net, slug: str) -> dict:
    return {"written": written_docs.listing(net, slug), "facts_waiting": doc_facts.waiting(net, slug),
            "to_draft": docs_outline.left(net, slug), "repository": repository_docs.listing(net, slug),
            "topics": [{"id": key, "title": title} for key, title in written_docs.TOPICS.items()],
            "pages": [{"id": key, "title": title, "about": about} for key, (title, about, _) in PAGES.items()]}


def build(net, slug: str, page: str) -> dict:
    title, about, make = PAGES[page]
    proj = net.project_row(slug)
    out = {"id": page, "title": title, "about": about, "sections": [], "unavailable": "", "tab": "",
           "built_at": time.time()}
    try:
        out["sections"] = make(net, proj)
    except Unavailable as why:
        out["unavailable"], out["tab"] = str(why), why.tab
    view_cache.save(net, proj, f"docs-{page}", out)
    _remember(net, proj, page, out)
    return out


def page(net, slug: str, name: str, cached: bool = False) -> dict:
    """One page. `cached`: the last one built, at once, or {"cache_miss": True}. Otherwise a fresh one, built off the
    request's thread: reading a large game's types takes seconds, and the window has only a few page workers."""
    if name not in PAGES:
        raise NetworkError(f"There is no Docs page called {name!r}. The pages are: {', '.join(PAGES)}.")
    if cached:
        return view_cache.load(net, net.project_row(slug), f"docs-{name}") or {"cache_miss": True}
    from .view_snapshots import cache
    return cache(net).latest(("docs", slug, name), None, lambda: build(net, slug, name), ttl=FRESH_SECONDS)


# ---------------------------------------------------------------------------------------------- the way back

# Pages whose rows name functions that the function's own record doesn't lead to: (page, section title) -> the words
# for a row, in documented_in
_LISTED = {"types": lambda row: row["name"], "assets": lambda row: row.get("format") or "",
           **dict.fromkeys(SUBJECTS, lambda row: row.get("why") or row.get("library") or row.get("format") or row.get("fact") or "")}
_reverse_lock = threading.Lock()


def _remember(net, proj, page: str, payload: dict | None) -> dict[str, list[str]]:
    """{function: what it is listed under} of a built page, kept in memory with the network it belongs to."""
    if page not in _LISTED:
        return {}
    out: dict[str, list[str]] = defaultdict(list)
    for section in (payload or {}).get("sections", ()):
        lists = [(key, kind) for key, _, kind in section["columns"]
                 if kind == "fns" or kind == "fn" and page in SUBJECTS]
        for row in section["rows"]:
            if what := _LISTED[page](row):
                for key, kind in lists:
                    for name in row[key] if kind == "fns" else (row[key],):
                        out[name].append(what)
    with _reverse_lock:
        net.__dict__.setdefault("_docs_listed", {})[proj["id"], page] = dict(out)
    return out


def documented_in(net, slug: str, function: str) -> dict:
    """The Docs pages a function appears on: [{"page", "title", "what"}]."""
    proj = net.project_row(slug)
    row = net.project_store(proj["id"]).one(
        "SELECT id, name, status, meta, description, description_source FROM functions WHERE project_id=? AND name=?", proj["id"], function)
    if row is None:
        return {"pages": []}
    meta, found = _meta(row), []
    if sdk := _sdk_of(row, meta):
        found.append(("sdk", f"{sdk['sdk']}, {sdk['library']}"))
    elif row["description"]:
        found.append(("code", "what it does"))
    if aside := _assembly_of(row, meta):
        found.append(("assembly", aside["why"]))
    for page in _LISTED:
        listed = net.__dict__.get("_docs_listed", {}).get((proj["id"], page))
        if listed is None:  # built before the app last started
            listed = _remember(net, proj, page, view_cache.load(net, proj, f"docs-{page}"))
        if what := Counter(listed.get(function, ())):
            names = list(what)
            found.append((page, ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")))
    written = [{"page": "doc:" + p["id"], "title": p["title"], "what": "written about it"}
               for p in written_docs.citing(net, slug, row["id"])]
    if facts := doc_facts.citing(net, slug, row["id"]):
        written.append({"page": written_docs.FACTS, "title": "Facts from agents", "what": facts[0]["text"]})
    return {"pages": written + [{"page": page, "title": PAGES[page][0], "what": what} for page, what in found]}


# ---------------------------------------------------------------------------------------------- for the agents

TEXT_ROWS = 40  # rows of a section an agent reads at once; `query` finds the rest
TEXT_NAMES = 8  # function names of a row's list
SEARCH_ROWS = 5  # matching rows shown of each page
REBUILD_SECONDS = 3600  # an agent takes a page this old as it is: what it lists changes slowly


def _row_text(row: dict, columns) -> str:
    said = []
    for key, _, kind in columns:
        value = row[key]
        if kind == "fns":
            value = f"{len(value)} functions" + (": " + ", ".join(value[:TEXT_NAMES]) if value else "") + (
                ", ..." if len(value) > TEXT_NAMES else "")
        elif kind == "addr" and value is not None:
            value = f"0x{value:X}"
        if value not in ("", None):
            said.append(str(value))
    if row.get("c"):
        said.append("\n" + row["c"])
    return " | ".join(said)


def _matching(section: dict, words: list[str]) -> list[dict]:
    def text(row):
        return " ".join([section["title"], *(" ".join(row[key]) if kind == "fns" else str(row[key])
                                             for key, _, kind in section["columns"]), row.get("c") or ""]).lower()
    return [row for row in section["rows"] if all(word in text(row) for word in words)] if words else section["rows"]


def as_text(net, slug: str, name: str, query: str = "") -> str:
    """A generated page as an agent reads it, its rows filtered by `query`. A layout's C only when asked for by name:
    all of them are far more than one question needs."""
    kept = view_cache.load(net, net.project_row(slug), f"docs-{name}")
    page = kept if kept and time.time() - kept.get("built_at", 0) < REBUILD_SECONDS else build(net, slug, name)
    lines = [f"# {page['title']}", page["about"]]
    if page["unavailable"]:
        return "\n".join([*lines, "", page["unavailable"]])
    words = query.lower().split()
    for section in page["sections"]:
        rows = _matching(section, words)
        lines += ["", f"## {section['title']} ({len(rows)}{' matching' if words else ''})"]
        lines += ["- " + _row_text(row if words else row | {"c": ""}, section["columns"]) for row in rows[:TEXT_ROWS]]
        if len(rows) > TEXT_ROWS:
            lines.append(f"{len(rows) - TEXT_ROWS} more: narrow them with query.")
    return "\n".join(lines)


def search_built(net, slug: str, query: str) -> list[str]:
    """The rows matching a search on pages already built. It builds none: a search would then pay for all of them."""
    proj, words, lines = net.project_row(slug), query.lower().split(), []
    for name in PAGES:
        for section in (view_cache.load(net, proj, f"docs-{name}") or {}).get("sections", ()):
            rows = _matching(section, words)
            lines += [f"- {name}, {section['title']}: {_row_text(row | {'c': ''}, section['columns'])}" for row in rows[:SEARCH_ROWS]]
            if len(rows) > SEARCH_ROWS:
                lines.append(f"  {len(rows) - SEARCH_ROWS} more: docs(page=\"{name}\", query=...)")
    return lines
