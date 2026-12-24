"""Third-party libraries a game links, told by the text they carry.

Games license code that isn't the console maker's SDK: sound engines, compression, a script language. Many of these
libraries hold a line that says what they are ("$Id: Krawall ...", zlib's copyright), which survives in a stripped
game. Finding it proves the library is in the image and which version it is, and nothing more: not which functions
are the library's. Those are named only where a function's own bytes prove it, from a source that may be cited
(`Console.sdk_assembly_identity`; the GBA's: consoles/gba/third_party_signatures.tsv).

A `Marker` is that line as a pattern, strict enough that game text can't be taken for it: a German game says "Was
soll der Krawall?", and credits thank a sound engine's makers. The markers any console's game can have are here
(MARKERS); a console adds the libraries made for it (`Console.third_party_markers`). A marker needs a real line seen
in a game or in the library's published source; a name remembered from somewhere is no marker.

An import and Check again look (`refresh`) and keep the answer in the project's settings, where the project's
Settings page, its Libraries panel and the agents' briefs read it.
"""

from __future__ import annotations

import mmap
import re
from dataclasses import dataclass
from pathlib import Path

KEY = "third_party"  # the project setting: {"revision", "found": [...]}; a function's identity has the library's name there
REVISION = 2  # raised when the markers or the functions known by their bytes change, so projects are looked at again
MAX_IMAGE = 256 << 20  # a cartridge or a program; never a whole disc image
PLACES = 8  # a compilation of several games holds the same line several times


@dataclass(frozen=True)
class Marker:
    name: str  # what the library is called
    maker: str
    kind: str  # "sound engine", as in "GAX Sound Engine by Shin'en Multimedia (sound engine)"
    # its line, over the image's bytes. Groups `version` and `date` are shown when there; `name` replaces the name
    pattern: re.Pattern[bytes]
    note: str = ""  # what finding it does and doesn't say, when that isn't "the library's code is linked"


MARKERS = (
    # the constants deflate_copyright and inflate_copyright, kept in every zlib so that a program names it
    Marker("zlib", "Jean-loup Gailly and Mark Adler", "compression library",
           re.compile(rb"(?:de|in)flate (?P<version>[01]\.\d+(?:\.\d+)*) Copyright \d{4}-\d{4} "
                      rb"(?:Jean-loup Gailly|Mark Adler) ")),
    # lua_ident
    Marker("Lua", "PUC-Rio", "script language",
           re.compile(rb"\$Lua: Lua (?P<version>[45]\.\d+(?:\.\d+)?) Copyright \(C\) \d{4}-\d{4} [ -~]*PUC-Rio")),
)


def find(image, markers) -> list[dict]:
    """The libraries `image` (bytes or a map of a file) names, one entry per library and version, by their first
    place in it: {"library", "maker", "kind", "version", "date", "note", "text", "places": [offset, ...]}."""
    found: dict[tuple, dict] = {}
    for marker in markers:
        for hit in marker.pattern.finditer(image):
            said = {key: " ".join(value.decode("latin-1").split()) for key, value in hit.groupdict().items() if value}
            name = said.get("name", marker.name)
            entry = found.setdefault((name, said.get("version", ""), said.get("date", "")), {
                "library": name, "maker": marker.maker, "kind": marker.kind, "version": said.get("version", ""),
                "date": said.get("date", ""), "note": marker.note,
                "text": hit[0].decode("latin-1").strip(), "places": []})
            if len(entry["places"]) < PLACES:
                entry["places"].append(hit.start())
    return sorted(found.values(), key=lambda entry: entry["places"][0])


def original_image(net, proj) -> Path | None:
    """The game's own file: a ROM project's, or the one an imported project's build asks for. None without one."""
    cfg = net.cfg(proj)
    root = Path(proj["root"])
    fork = net.fork_slug(proj["slug"])
    if fork:
        _, fp, _ = net.forks.get(proj["slug"])
        # the selected version's input, as setup finds it: versioned splat configurations and manifests included
        name, root = fp.needs(cfg.get("version")).get("path"), fp.root
    else:
        name = (cfg.get("rom") or {}).get("file") if net.is_rom(proj) else None
    if not isinstance(name, str) or not name:
        return None
    try:
        path = (root / name).resolve()
        if fork:
            path.relative_to(root.resolve())  # (an imported project's own files name it: nothing outside its folder)
    except (OSError, ValueError):
        return None
    return path


def proven(net, proj) -> dict[str, int]:
    """{library: how many of the project's functions are its, by their own bytes or their place among such}."""
    return {row["library"]: row["n"] for row in net.project_store(proj["id"]).all(
        "SELECT library, COUNT(*) AS n FROM (SELECT COALESCE(json_extract(meta, '$.verified_assembly.third_party'), "
        "json_extract(meta, '$.sdk_identity.third_party')) AS library FROM functions WHERE project_id=? AND meta LIKE "
        "'%\"third_party\"%') WHERE library IS NOT NULL GROUP BY library", proj["id"])}


def with_functions(found: list[dict], functions: dict[str, int], markers) -> list[dict]:
    """The libraries found by their text, each with the number of its functions, and those only functions show: a game
    can keep its library's version line compressed, or not at all."""
    out = [{**entry, "functions": functions.get(entry["library"], 0)} for entry in found]
    for name in sorted(set(functions) - {entry["library"] for entry in found}):
        marker = next((m for m in markers if m.name == name), None)
        out.append({"library": name, "maker": marker.maker if marker else "", "kind": marker.kind if marker else "library",
                    "version": "", "date": "", "note": "", "text": "", "places": [], "functions": functions[name]})
    return out


def refresh(net, proj, log=lambda *_: None) -> list[dict] | None:
    """Look for the libraries again and keep what is found. Returns those that weren't known before, or None when
    there is no file to look in (what an earlier look found then stays)."""
    if net.project_missing(proj):
        return None  # (its folder is gone: opening an imported one would make it again)
    path = original_image(net, proj)
    try:
        if path is None or not path.is_file() or not 0 < path.stat().st_size <= MAX_IMAGE:
            return None
        with path.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as image:
            markers = (*MARKERS, *net.console(proj).third_party_markers)
            found = with_functions(find(image, markers), proven(net, proj), markers)
    except OSError:
        return None
    before = net.cfg(proj).get(KEY) or {}
    if before != (now := {"revision": REVISION, "found": found}):
        net._update_cfg(proj["slug"], lambda cfg: cfg.update({KEY: now}))
    known = {title(entry) for entry in before.get("found", ())}
    new = [entry for entry in found if title(entry) not in known]
    for entry in new:
        log(f"Third-party library in the game: {describe(entry)}.")
    return new


def stale(cfg) -> bool:
    """Whether this version's markers haven't been looked for in the project."""
    return (cfg.get(KEY) or {}).get("revision") != REVISION


def title(entry: dict) -> str:
    """"GAX Sound Engine 2.01b (Jun 22 2001)"."""
    return " ".join(filter(None, (entry["library"], entry["version"], entry["date"] and f"({entry['date']})")))


def describe(entry: dict) -> str:
    return (title(entry) + (f" by {entry['maker']}" if entry["maker"] else "") + f", {entry['kind']}"
            + (f"; {entry['note']}" if entry["note"] else ""))


def evidence(entry: dict) -> str:
    """What shows the library is there, and how much of it is known."""
    n = entry["functions"]
    said = [f"its own text is at 0x{entry['places'][0]:X} in the game file"] if entry["places"] else []
    said.append(f"{n} of the project's functions {'is' if n == 1 else 'are'} its, by their bytes" if n else
                "which functions are its isn't known")
    return ", ".join(said)


def _listed(cfg) -> str:
    return "; ".join(f"{describe(entry)} ({evidence(entry)})" for entry in (cfg.get(KEY) or {}).get("found", ()))


def facts(cfg) -> str:
    """The project pages' text."""
    if KEY not in cfg:
        return "Not looked for yet: click Check again"
    return _listed(cfg) or "None recognised"


def brief(cfg) -> list[str]:
    """The agents' line: what the game links, and that this names no function."""
    found = _listed(cfg)
    if not found:
        return []
    return ["", f"Third-party code in this game: {found}. Don't name or describe another function as the library's "
                "unless its own code or data shows it."]
