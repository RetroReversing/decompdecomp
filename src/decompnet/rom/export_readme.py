"""The README of an exported project and of its published repository, and how an older one becomes it.

What we write is between HTML comments, a block each: `about`, `details`, `progress`, `visuals`, `port`, `guide`. The
save keeps the counts current (app/save_readme.py); this module writes the words around them (`about` and `guide`), from
build.json and what is in the folder. Everything outside the blocks is the owner's and stays as written.

Exports used to write one plain page that nothing refreshed. 260 repositories said "0 of 5820 functions are C" under a
live "6,665 / 6,665", never named the ROM they need, never linked their docs, and asked people to keep a public
repository to themselves. `refresh` turns such a page into this one: a paragraph the old template wrote is recognised
whole (OLD) and dropped, anything else is kept."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from ..readme_links import DECOMPDECOMP, START_YOUR_OWN

# In the order they are shown
BLOCKS = ("about", "details", "progress", "visuals", "port", "guide")
OURS = ("about", "guide")

# The paragraphs earlier exports wrote, as `_fingerprint` sees them (without numbers and line breaks). A changed
# paragraph has another fingerprint, so words an owner edited are never dropped.
OLD = frozenset({
    "f692e7b4256c",  # keep this tree to yourself
    "f56550a60306",  # start your own decompilation
    "eb7581f0ea30",  # open in decompdecomp
    "527be66527e1", "88ba4ddd5daf",  # keep going with any tool (GBA)
    "4a76920e2d9e",  # the first build disassembles (GBA)
    "25d4e9093c88", "d12b7a6374f0", "663e07de90e6", "e6f491039329", "eae947f53095",  # the build's steps
    "1f51a9db3330", "d78058259cdd", "57631d519b18", "6a6a7870d5c4", "b88822694c88",  # and a compressed cartridge's
    "82a2b622949a", "c62c263cafd0",  # what a compressed cartridge's build checks
    "4cb94be94716", "609dd26f325c", "fc8c4973fa42", "56af1cc70064", "d377aac143fb",  # the layout table
})
OLD_HEADINGS = frozenset({"## Build", "## Layout", "## Open in decompdecomp"})
OLD_INTRO = re.compile(
    r"A matching decompilation of .+? for the [^.]+?, started with \[decompdecomp\]\([^)]*\)\. "
    r"[\d,]+ of [\d,]+ functions are C that .+? the rest (?:are|is) still assembly\. "
    r"`build\.py` rebuilds the (?:game|ROM) from this tree and checks it against your original, byte for byte\."
    r"(?: The original it was made from has SHA-1 `[0-9a-f]{40}`\.)?")
OLD_NOTES = re.compile(r"## Notes(?: - `[^`]+`: kept as assembly, .+?)+")

BUILD_STEPS = """2. `python3 -m pip install -r requirements.txt` (Python 3.9 or later), unless decompdecomp is installed.
3. `python3 build.py`. With decompdecomp installed it uses decompdecomp's period compiler and assembler; without it,
   the first build downloads the same pinned compiler and binutils (checked against their SHA-256) into
   `~/.cache/decompdecomp-build` (`DECOMP_TOOLS` picks another folder). On macOS the MIPS binutils are built from
   their pinned source, as some compilers are on Apple Silicon: that needs Xcode's command line tools, and Intel
   programs run under Rosetta. Before it downloads proprietary software the build asks; `DECOMP_ACCEPT_LICENSES=1`
   answers yes. Only `python3 build.py check NAME`, which uses its matcher, needs decompdecomp."""


def block(name: str, content: str) -> str:
    return f"<!-- decompdecomp:{name}:start -->\n{content}\n<!-- decompdecomp:{name}:end -->"


def _pattern(name: str) -> re.Pattern:
    return re.compile(f"<!-- decompdecomp:{name}:start -->\n?(.*?)\n?<!-- decompdecomp:{name}:end -->", re.S)


def _marks(text: str, name: str) -> tuple[int, int]:
    return text.count(f"<!-- decompdecomp:{name}:start -->"), text.count(f"<!-- decompdecomp:{name}:end -->")


def _fingerprint(paragraph: str) -> str:
    words = " ".join(re.sub(r"\d[\d,]*", "N", paragraph).split())
    return hashlib.sha256(words.encode()).hexdigest()[:12]


def facts(build: dict) -> dict | None:
    """What the page says about the game, from build.json. None: a build.json that names no game (another tool's),
    which gets no page."""
    if not build.get("sha1") or not build.get("platform") or not build.get("image"):
        return None
    cartridge = build.get("cartridge") or {}
    functions = [*(build.get("functions") or ()), *(build.get("overlay_functions") or ())]
    return {
        "title": build.get("title") or "this game", "platform": build["platform"], "image": build["image"],
        "output": build.get("output") or "build/game.z64", "sha1": cartridge.get("sha1") or build["sha1"],
        "cartridge": {k: v if k == "image" else True for k, v in cartridge.items() if v},
        "overlays": bool(build.get("overlay_functions")), "kept": build.get("kept_as_assembly"),
        "written": sum(1 for f in functions if f.get("c") and not f.get("inline_asm")),
        "inline_asm": sum(1 for f in functions if f.get("c") and f.get("inline_asm")),
        "total": len(build.get("functions") or ()) + (build.get("overlay_total") or 0)}


def named(game: dict, console, name: str, rom: dict) -> dict:
    """`game` with what only the project knows: its real title, and what the ROM's header says."""
    return {**game, "title": console.full_title(name, rom), "region": rom.get("region"), "code": rom.get("game_code"),
            "version": rom.get("version"), "size": rom.get("size") if rom.get("sha1") == game["sha1"] else None}


def _console(platform: str) -> str:
    from .. import consoles
    return consoles.get(platform).name


def _about(game: dict) -> str:
    region = f", {game['region']}" if game.get("region") else ""
    return f"""A matching decompilation of **{game['title']}** ({_console(game['platform'])}{region}): C code that the game's original
compiler turns back into exactly the original bytes. Made with {DECOMPDECOMP}.

> [!IMPORTANT]
> **Bring your own copy of the game.** This repository holds no ROM, graphics, sound or other game data. The build
> reads what it needs from your copy, and checks its result against it byte for byte."""


def _game_table(game: dict) -> str:
    name = game["cartridge"].get("image") or game["image"]
    rows = [("File name", f"`{name}`"), ("Region", game.get("region")),
            ("Game code", game.get("code") and f"`{game['code']}`"),
            ("Revision", f"1.{game['version']}" if game["platform"] == "n64" and isinstance(game.get("version"), int) else ""),
            ("Size", f"{game['size']:,} bytes" if game.get("size") else ""), ("SHA-1", f"`{game['sha1']}`")]
    first, *rest = [f"| {k} | {v} |" for k, v in rows if v]
    return "\n".join([first, "| :-- | :-- |", *rest])


def _build(game: dict, root: Path) -> str:
    cartridge = game["cartridge"]
    if cartridge:
        kind = "runtime-decoded" if cartridge.get("byte_cipher_ranges") else "expanded"
        first = (f"1. Put two files here, both ignored by Git: `{cartridge['image']}`, your original copy, and "
                 f"`{game['image']}`, its\n   {kind} image. decompdecomp makes both when it imports your ROM and exports it; "
                 "your copy alone is not enough.")
    else:
        first = f"1. Put your own copy of the game here as `{game['image']}` (it is in `.gitignore`; never commit it)."
    if game["platform"] == "gba":
        steps = "2. `python3 build.py` (needs decompdecomp installed, for agbcc, luvdis and the Arm GNU toolchain)."
    elif (root / "requirements.txt").is_file():
        steps = BUILD_STEPS
    else:
        steps = "2. `python3 build.py` (it uses decompdecomp's period compiler and assembler, so decompdecomp must be installed)."
    text = f"""## Build

You need this exact version of the game:

{_game_table(game)}

{first}
{steps}

A good build ends with a line that starts `identical: {game['output']} matches`. Anything else is not a match."""
    if game["platform"] == "gba":
        text += ("\nThe first build disassembles your copy with [luvdis](https://github.com/aarant/luvdis) into `asm/`, "
                 "using the names in `functions.cfg`.")
    if cartridge:
        text += "\n\n" + (
            "The build compares the linked image with what the game decodes at run time, then checks the original "
            "cartridge. A change that alters bytes has to be encoded again." if cartridge.get("byte_cipher_ranges") else
            "The build compares the linked image with the original compressed programs, then checks the original "
            "cartridge. A change that alters bytes has to be compressed again."
            if any(cartridge.get(k) for k in ("runtime_zlib", "indexed_archive", "table_overlays", "gzip_boot_ranges",
                                              "paged_boot_ranges")) else
            "The build compares the expanded image first, then puts its compressed blocks back together and checks the "
            "whole cartridge. Changes that don't fit the original compression need a general compressor.")
    if game["overlays"]:
        text += ("\n\nC for relocatable overlays is compiled and checked against the original bytes and relocations, then "
                 "written into the original section. Other overlay text and data come from your copy.")
    return text + """

| Command | What it does |
| :-- | :-- |
| `python3 build.py` | Rebuilds the game and compares it with your copy. |
| `python3 build.py status` | Counts the functions built from C. |
| `python3 build.py check NAME` | Checks one function (needs decompdecomp). |
| `python3 build.py targets` | Makes the targets for [objdiff](https://github.com/encounter/objdiff), to compare instructions. |"""


def _layout(game: dict, root: Path) -> str:
    published = (root / "progress").is_dir()
    gba = game["platform"] == "gba"
    rows = [("src/", "The C, one file per function."),
            ("include/", "Types, structs and prototypes worked out so far. `common.h` is shared by every file."),
            ("docs/", "How the game works, written from the decompiled code."),
            ("asm/", "Assembly of what isn't C yet. Made from your copy, never committed."),
            ("progress/", "The project as decompdecomp saves it: closest attempts, names, notes and compiler settings."),
            ("nonmatching/", "The closest C for functions that don't match yet."),
            ("functions.cfg", "Every function's address and name. Rename here, then delete `asm/`."),
            ("build.json", "How each file is built, with its compiler. `build.py` reads it."),
            ("objdiff.json", "The list of functions for objdiff.")]
    made = {"asm/"}  # (from the ROM: a visitor's fresh clone has none)
    skip = {"nonmatching/"} if published else set()
    if not gba:
        skip.add("functions.cfg")
    lines = [f"| `{name}` | {what} |" for name, what in rows
             if name not in skip and (name in made or (root / name.rstrip("/")).exists())]
    return "## What's in here\n\n| Path | What it is |\n| :-- | :-- |\n" + "\n".join(lines)


def _documents(root: Path) -> str:
    named = [("docs/README.md", "How the game works", "its parts, data and formats"),
             ("MATCHING.md", "Matching notes", "how this game's compilers behave, and what worked here"),
             ("AGENTS.md", "Working on it", "the steps and rules for people and AI agents"),
             ("CONTRIBUTING.md", "Contributing", "how to send changes"),
             ("NOTICE.md", "Notices", "who owns what, and the tools' licences")]
    links = [f"- [{title}]({path}): {what}." for path, title, what in named if (root / path).is_file()]
    return "## Documentation\n\n" + "\n".join(links) if links else ""


def _help(root: Path) -> str:
    best = next((f"`{name}/`" for name in ("progress/best", "nonmatching") if (root / name).is_dir()), "")
    attempts = f"\n  {best} holds the closest C so far, so start there." if best else ""
    return f"""## How to help

- **Match a function**, if any are left (the counts are at the top).{attempts}
  Write C that compiles to the same bytes; a near match doesn't count.
- **Make the C easier to read.** Replace `func_...` and `D_...` with real names, and offsets with structs. The build
  must stay identical.
- **Explain it.** Write down what a function, a structure or a file format is for.

The easiest way is [decompdecomp](https://github.com/RetroReversing/decompdecomp): choose **New project → Open a saved
project**, give it this repository's address or folder, and pick your own copy of the game. Any other editor works too."""


CREDITS = f"""## How it was made

AI agents running in decompdecomp helped write this code. Every function counted as matched was compiled and compared
with the original, byte for byte. Names, types and comments are not checked that way: they are a best reading, and some
will be wrong.

{START_YOUR_OWN}

## Legal

This is an unofficial project, not affiliated with or endorsed by the game's publisher or developers. The game's code,
data and trademarks belong to their rights holders, and nothing here grants rights to them. Never commit a ROM, `asm/`
or extracted assets.

<!-- decompdecomp rewrites what is between its start and end comments. Write your own text outside them. -->"""


def _guide(game: dict, root: Path) -> str:
    parts = [_build(game, root), _layout(game, root), _documents(root), _help(root)]
    if game["kept"]:
        parts.append("## Kept as assembly\n\nThese have matching C that this build can't use yet:\n\n"
                     + "\n".join(f"- `{name}`: {why}" for name, why in game["kept"]))
    return "\n\n".join([*filter(None, parts), CREDITS])


def heading(title: str) -> str:
    return f"# {title} (decompilation)"


def page(game: dict, root: Path) -> str:
    """A new export's README. It has no save beside it yet, so its counts are the build's."""
    count = f"- **Completion:** {game['written']:,} of {game['total']:,} functions are C; the rest are still assembly."
    if game["inline_asm"]:
        count += f"\n- **Inline asm:** {game['inline_asm']:,} more are C with a few instructions of inline assembly."
    return "\n\n".join([heading(game["title"]), block("about", _about(game)), block("progress", count),
                        block("guide", _guide(game, root))]) + "\n"


def _owners(text: str, kept_known: bool) -> list[str]:
    """What the owner wrote in an old page: every paragraph the template didn't, under its own heading. A template
    heading goes too, unless the owner wrote something under it."""
    kept, waiting = [], None
    fence = False
    paragraphs, current = [], []
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            fence = not fence
        if not line.strip() and not fence:
            if current:
                paragraphs.append("\n".join(current))
            current = []
        else:
            current.append(line)
    if current:
        paragraphs.append("\n".join(current))
    for paragraph in paragraphs:
        words = " ".join(paragraph.split())
        if words in OLD_HEADINGS:
            waiting = paragraph
        elif (_fingerprint(paragraph) in OLD or OLD_INTRO.fullmatch(words)
              or kept_known and OLD_NOTES.fullmatch(words)):
            continue
        else:
            if waiting and not re.match(r"#{1,2} ", words):
                kept.append(waiting)
            waiting = None
            kept.append(paragraph)
    return kept


def refresh(text: str, game: dict, root: Path, names=()) -> str:
    """`text` with our words as they are today. `names` are the titles the project has gone by: a heading that is
    exactly an old one of ours takes the game's real title. A page the owner wrote themself, one whose block marks are
    broken, or one whose owner deleted a block of ours is left alone."""
    newline = "\r\n" if "\r\n" in text else "\n"
    plain = text.replace("\r\n", "\n")
    marks = {name: _marks(plain, name) for name in BLOCKS}
    if any(count not in ((0, 0), (1, 1)) for count in marks.values()):
        return text
    present = {name for name, count in marks.items() if count == (1, 1)}
    fresh = {"about": _about(game), "guide": _guide(game, root)}
    first, _, rest = plain.partition("\n")
    if first in {heading(name) for name in names}:
        first = heading(game["title"])
    if present & set(OURS):
        plain = first + "\n" + rest
        for name in present & set(OURS):
            plain = _pattern(name).sub(lambda _, name=name: block(name, fresh[name]), plain)
        return plain.replace("\n", newline)
    if not any(OLD_INTRO.fullmatch(" ".join(p.split())) for p in re.split(r"\n\s*\n", plain)):
        return text
    held = {name: _pattern(name).search(plain)[1].strip("\n") for name in present}
    for name in present:
        rest = _pattern(name).sub("\n\n", rest)
    order = [block(name, {**held, **fresh}[name]) for name in BLOCKS if name in held or name in fresh]
    return ("\n\n".join([first, *order, *_owners(rest, game["kept"] is not None)]) + "\n").replace("\n", newline)


_facts: dict = {}  # {build.json's path: ((mtime, size), facts)}


def read(root: Path) -> dict | None:
    """The build.json of `root`, read again only when the file changes: a save asks after every match, and a big game's is
    several megabytes."""
    path = Path(root) / "build.json"
    try:
        stat = path.stat()
        stamp = (stat.st_mtime_ns, stat.st_size)
        known = _facts.get(str(path))
        if known and known[0] == stamp:
            return known[1]
        build = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(build, dict):
        return None
    found = facts(build)
    if len(_facts) >= 512:
        _facts.clear()
    _facts[str(path)] = (stamp, found)
    return found
