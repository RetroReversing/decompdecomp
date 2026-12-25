"""The Docs pages every game has: Audio, Graphics and Collision.

Every game makes sound, draws and tests what touches what, so these three are always there, with what the project knows
so far or, where that is nothing, what would fill them. Each gathers one subject from the places the other pages are
sorted by: the libraries (by the names the console's SDK gives its functions, `Console.sdk_subjects`), the formats and
samples the ROM scan recognised, the facts agents found and the user kept, and the game's own functions.

A function is on a page for a reason the page shows: its name, folder, file or description says so, it calls the
subject's library, or it uses the subject's data. The first of those that holds is the one shown, surest first. None is
proof of what the function does, so the reason is a column and not left to be guessed.
"""

from __future__ import annotations

import logging
import re
from collections import Counter, defaultdict
from dataclasses import dataclass

from ..network import NetworkError
from . import doc_facts, sdk_functions, third_party, written_docs

log = logging.getLogger("decompdecomp")

# A name in words: "playSFXSound_2" -> play, SFX, Sound
_WORDS = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+")
_FILE = re.compile(r"\S+(\.\w{2,4})")  # an asset called after its file ("tahoe151.uso"): the format is the kind of file
_PIXELS = re.compile(r"(\d+)×(\d+)")
NAMED = 3  # library functions or assets a reason names


@dataclass(frozen=True)
class Subject:
    id: str
    title: str
    about: str
    names: re.Pattern  # a word of a function's name, folder or file, or of a library's name or kind
    prose: re.Pattern  # what a description or a fact says
    kinds: tuple[str, ...]  # of the ROM scan's regions and assets (rom_explorer.KINDS)
    what: str  # "sound and music", in a sentence


def _any(words: str) -> re.Pattern:
    return re.compile(rf"(?:{words})", re.IGNORECASE)


AUDIO = Subject(
    "audio", "Audio", "How the game makes sound: its audio libraries, the formats of its samples and music, and the "
    "functions that play them.",
    _any("audio|sounds?|snd|musics?|mus|sfx|songs?|voices?|midi|bgm|v?adpcm|vag|reverb|jingles?|sequencer|soundtrack"),
    re.compile(r"\b(?:audio|sounds?|music|songs?|sfx|midi|adpcm|reverb|sound effects?)\b", re.IGNORECASE),
    ("audio", "music sequence", "audio sequence"), "sound and music")
GRAPHICS = Subject(
    "graphics", "Graphics", "How the game draws: its graphics libraries, the formats of its images and models, and the "
    "functions that put them on screen.",
    _any("gfx|graphics?|draws?|drawing|render(?:s|er|ers|ing)?|textures?|tex|sprites?|mesh(?:es)?|poly(?:gons?)?|palettes?"
         "|viewport|framebuffer|shaders?|billboards?|tlut"),
    re.compile(r"\b(?:graphics|draws?|drawn|drawing|render(?:s|ed|er|ing)?|textures?|sprites?|mesh(?:es)?|polygons?|palettes?"
               r"|display lists?|framebuffers?|viewport)\b", re.IGNORECASE),
    ("image", "3d model", "palette", "animation", "font", "microcode"), "graphics")
COLLISION = Subject(
    "collision", "Collision", "How the game tells what touches what: its collision data and the functions that test it.",
    _any("collisions?|collid(?:e|es|ed|er|ers|ing|able)|coll|hit(?:box|boxes|test)|hurtbox(?:es)?|intersect(?:s|ion|ions)?|raycasts?"),
    re.compile(r"\b(?:collisions?|collid(?:e|es|ed|er|ers|ing)|hit ?box(?:es)?|hurt ?box(?:es)?|intersect(?:s|ed|ing|ions?)?"
               r"|ray ?casts?|bounding (?:box|sphere)(?:es|s)?)\b", re.IGNORECASE),
    ("collision",), "collision")


def _named(subject: Subject, text) -> bool:
    return any(subject.names.fullmatch(word) for word in _WORDS.findall(text or ""))


def _sdk_names(net, proj, subject: Subject) -> re.Pattern | None:
    pattern = net.console(proj).sdk_subjects.get(subject.id)
    return re.compile(pattern) if pattern else None


def _library(net, proj, subject: Subject, rows) -> tuple[list[dict], dict[int, str]]:
    """(the subject's SDK and library functions, {address: name} of them)."""
    from . import docs_view
    sdk, catalog = _sdk_names(net, proj, subject), sdk_functions.load_catalog(net.console(proj))
    found, addresses = [], {}
    for r in rows:
        known = docs_view._sdk_of(r)
        if known is None:
            continue
        if known["evidence"] == "Its name" and (entry := sdk_functions.lookup(catalog, r["name"])):
            known["library"] = entry.library
        # (an identity may list several names; the words also know a library nobody wrote a pattern for)
        names = {part.strip() for name in (r["name"], known["sdk"], known["library"]) for part in name.split(" / ")}
        if not any(_named(subject, name) or sdk and sdk.fullmatch(name) for name in names):
            continue
        found.append(known | {"address": r["vram"], "about": r["description"] or "", "size": r["size"] or 0})
        addresses[r["vram"]] = r["name"]
    return found, addresses


def _scan(net, proj) -> tuple[dict | None, str]:
    """(ROM Explorer's last scan, why there is none)."""
    from . import rom_explorer
    try:
        state = rom_explorer._read(net, proj) if rom_explorer._source(net, proj) is not None else None
    except (OSError, NetworkError, KeyError, ValueError) as error:  # (a game file that was moved: the rest still stands)
        log.warning("the Docs pages of %s are built without its scan: %s", proj["slug"], error)
        state = None
    if state is None:
        return None, "ROM Explorer can't read this project's game image, so its data hasn't been looked at."
    if not state["report"]:
        return None, "The game file hasn't been scanned yet. Scan it in ROM Explorer and the formats found are listed here."
    return state, ""


def _regions(state, subject: Subject) -> list[tuple[dict, str]]:
    """The scan's regions of the subject, with what each is (the user's own label first)."""
    out = []
    for region in (state or {"report": {"regions": ()}})["report"]["regions"]:
        said = (state["annotations"].get(region["id"]) or {}).get("kind")
        kind = said or (region.get("detected_asset") or {}).get("kind") or region["kind"]
        if kind in subject.kinds:
            out.append((region, kind))
    return out


def _users(region) -> set[str]:
    return ({ref["function"] for ref in region["references"]}
            | {ref["function"] for ref in (region.get("detected_asset") or {}).get("loader_refs", [])})


def _format(asset: dict, kind: str) -> str:
    from .docs_view import ONE_OF_MANY
    label = ONE_OF_MANY.sub("", asset.get("label") or "")
    return f"{file[1]} file" if (file := _FILE.fullmatch(label)) else label or kind


def _formats(regions) -> list[dict]:
    formats: dict[tuple, dict] = {}
    for region, kind in regions:
        asset = region.get("detected_asset") or {}
        name = _format(asset, kind)
        entry = formats.setdefault((name, kind, asset.get("confidence") or ""), {
            "format": name, "kind": kind, "confidence": asset.get("confidence") or "", "count": 0, "size": 0,
            "first": region["start"], "how": asset.get("reason") or "", "users": set()})
        entry["count"] += 1
        entry["size"] += asset.get("size") or region["size"]
        entry["users"] |= _users(region)
    return [entry | {"users": sorted(entry["users"])} for entry in formats.values()]


def _samples(regions) -> list[dict]:
    """The recorded samples by codec and rate. Two banks may lead to one sample: it is counted once."""
    seen, kinds = set(), {}
    for region, kind in regions:
        if kind != "audio":
            continue  # a sequence's songs are listed the same way
        samples = (region.get("detected_asset") or {}).get("samples")
        for sample in samples if isinstance(samples, list) else ():
            if not isinstance(sample, dict) or not sample.get("codec") or sample.get("offset") in seen:
                continue
            if sample.get("offset") is not None:
                seen.add(sample["offset"])
            entry = kinds.setdefault((sample["codec"], sample.get("rate")), {
                "codec": sample["codec"], "rate": sample.get("rate"), "count": 0, "looped": 0, "size": 0})
            entry["count"] += 1
            entry["looped"] += bool(sample.get("loop"))
            entry["size"] += sample.get("encoded_size") or sample.get("size") or 0
    return list(kinds.values())


def _images(regions) -> list[dict]:
    sizes: dict[tuple, dict] = {}
    for region, kind in regions:
        asset = region.get("detected_asset") or {}
        width, height = asset.get("width"), asset.get("height")
        if not (width and height) and (said := _PIXELS.search(asset.get("label") or "")):
            width, height = int(said[1]), int(said[2])
        if kind != "image" or not (width and height):
            continue
        name = _format(asset, kind)
        entry = sizes.setdefault((name, width, height), {"format": name, "width": width, "height": height, "count": 0, "size": 0})
        entry["count"] += 1
        entry["size"] += asset.get("size") or region["size"]
    return list(sizes.values())


def _some(names) -> str:
    names = sorted(set(names))
    return ", ".join(names[:NAMED]) + (f" and {len(names) - NAMED} more" if len(names) > NAMED else "")


def _own(net, proj, subject: Subject, rows, library: dict[int, str], regions) -> list[dict]:
    """The game's own functions of the subject, each with the reason it is one."""
    from . import docs_view
    uses = defaultdict(set)
    for region, kind in regions:
        asset = region.get("detected_asset") or {}
        for name in _users(region):
            uses[name].add(asset.get("label") or kind)
    calls = {}
    if library and net.is_rom(proj):  # (a project-mode function's calls aren't stored)
        # Overlays share addresses: a call to one names no single function
        held = Counter(r["vram"] for r in rows)
        calls = net.xrefs(proj)["calls"]
        calls = {address: [library[to] for to in calls.get(address, ()) if to in library and held[to] == 1]
                 for address, n in held.items() if n == 1}
    out = []
    for r in rows:
        if docs_view._sdk_of(r):
            continue
        if _named(subject, r["name"]):
            why = "Its name"
        elif _named(subject, r["source_folder"]):
            why = f"Filed in {r['source_folder']}"
        elif _named(subject, r["unit"]):
            why = f"In {r['unit']}"
        elif subject.prose.search(r["description"] or ""):
            why = "Its description"
        elif called := calls.get(r["vram"]):
            why = f"Calls {_some(called)}"
        elif r["name"] in uses:
            why = f"Uses {_some(uses[r['name']])}"
        else:
            continue
        out.append({"name": r["name"], "address": r["vram"], "about": r["description"] or "", "why": why,
                    "evidence": "Matched C" if r["status"] == "matched" else "Not matched yet"})
    return out


def _facts(net, slug: str, subject: Subject, known: set[str]) -> list[dict]:
    return [{"fact": written_docs.LINK.sub(r"\2", fact["text"]), "basis": fact["basis_title"],
             "functions": [name for name in fact["cites"] if name in known]}
            for fact in doc_facts.listing(net, slug)
            if fact["status"] == doc_facts.KEPT and subject.prose.search(written_docs.LINK.sub(" ", fact["text"]))]


def build(net, proj, subject: Subject) -> list[dict]:
    from .docs_view import _rows, _section
    rows = _rows(net, proj, "name, vram, size, status, meta, description, description_source, source_folder, unit")
    library, addresses = _library(net, proj, subject, rows)
    state, unread = _scan(net, proj)
    regions = _regions(state, subject)
    groups: dict[tuple, dict] = {}
    for f in library:
        entry = groups.setdefault((f["library"], f["version"]), {"library": f["library"], "version": f["version"],
                                                                 "evidence": "Its functions", "size": 0, "functions": []})
        entry["size"] += f["size"]
        entry["functions"].append(f["name"])
    for entry in (net.cfg(proj).get(third_party.KEY) or {}).get("found", ()):
        if _named(subject, entry["kind"]) or _named(subject, entry["library"]):
            groups[third_party.title(entry), "names itself"] = {
                "library": third_party.title(entry), "version": entry.get("version") or "",
                "evidence": third_party.evidence(entry), "size": None, "functions": []}
    sections = [] if subject is COLLISION and not groups else [_section(
        "Libraries", f"Code for {subject.what} that came with the console's SDK or another library.",
        [("library", "Library", "text"), ("version", "Version", "text"), ("functions", "Functions", "fns"),
         ("size", "Code", "bytes"), ("evidence", "Recognised by", "text")], list(groups.values()), sort="-functions",
        empty=f"No {subject.id} library has been recognised yet.")]
    sections.append(_section(
        "Formats", "Recognised in the game file. A tentative one looks right but nothing in the game's code confirms it yet.",
        [("format", "Format", "text"), ("kind", "Kind", "text"), ("count", "Found", "num"), ("size", "Size", "bytes"),
         ("confidence", "Confidence", "text"), ("first", "First at", "addr"), ("users", "Used by", "fns"),
         ("how", "How it was recognised", "text")], _formats(regions), sort="-size",
        empty=unread or f"The last scan of the game file recognised no {subject.id} format."))
    if subject is AUDIO and (samples := _samples(regions)):
        sections.append(_section(
            "Samples", "The recorded sounds in the banks above, by how they are encoded and the rate decompdecomp plays them at. "
            "Not every format stores its rate, so check it in the code before relying on it.",
            [("codec", "Codec", "text"), ("rate", "Rate (Hz)", "num"), ("count", "Samples", "num"),
             ("looped", "That loop", "num"), ("size", "Size", "bytes")], samples, sort="-count"))
    if subject is GRAPHICS and (images := _images(regions)):
        sections.append(_section(
            "Image sizes", "The images above by format and size in pixels.",
            [("format", "Format", "text"), ("width", "Width", "num"), ("height", "Height", "num"), ("count", "Images", "num"),
             ("size", "Size", "bytes")], images, sort="-count"))
    if facts := _facts(net, proj["slug"], subject, {r["name"] for r in rows}):
        sections.append(_section(
            "What agents found", "Facts you kept, and what each rests on.",
            [("fact", "Fact", "text"), ("basis", "Rests on", "text"), ("functions", "Functions", "fns")], facts, sort="-functions"))
    sections.append(_section(
        "The game's functions", f"The game's own code for {subject.what}, and why each function is listed. A reason is a "
        "lead, not proof of what the function does.",
        [("address", "Address", "addr"), ("name", "Function", "fn"), ("about", "What it does", "text"),
         ("why", "Why it's here", "text"), ("evidence", "Based on", "text")],
        _own(net, proj, subject, rows, addresses, regions), sort="address",
        empty=f"No function is known to be about {subject.what} yet. One is listed here once its name, folder or description "
              "says so" + ("." if subject is COLLISION else ", or it calls one of the libraries above.")))
    if library:
        sections.append(_section(
            "Library functions", "",
            [("address", "Address", "addr"), ("name", "Function", "fn"), ("library", "Library", "text"),
             ("about", "What it does", "text"), ("evidence", "Recognised by", "text")], library, sort="address"))
    return sections
