"""Write the fingerprints of the GAX Sound Engine's functions, from community decompilations that name them.

    uv run python tools/gba_gax_signatures.py --linked <a decomp's built .elf> --linked-map <its .map> \\
        --source <shinen-gax-decomp> --games <folder of your own GBA games> [<more folders>]

GAX (Shin'en Multimedia) was never published, so unlike the libraries of tools/gba_third_party_signatures.py its names
come from people who decompiled it, and its bytes from games. The table (src/decompnet/consoles/gba/gax_signatures.tsv)
has the same format: hashes of whole bodies, sizes, names, and the fields a linker writes. No code.

Two sources, each read and never run:
- `--linked`: a decompilation of a game with GAX 2.01D that builds the game byte for byte (GPL-3.0). Its program holds
  the game's own bytes under its authors' names; its map says which are from lib/gax.
- `--source`: the decompilation of GAX 3.05A itself (shinen-gax-decomp, no licence stated), work in progress. Its C is
  compiled here with the compiler and flags it names, its ARM code assembled.
The table's first line gives the address and commit of both.

Neither is taken at its word. `--games` is the proof: a body is kept only if it is, byte for byte, in a game that
carries GAX's own version text, and never if a game without that text has it. That drops a decompiled function that
isn't exact yet, and it is why a third decompilation isn't a source: what it calls GAX is another sound driver, in some
200 games that have no GAX text and in none that has (but for two-game cartridges, one game with each). The games are
only read, in memory; their number is noted in the table, not their names.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import tempfile
import zipfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
from functools import partial
from pathlib import Path

from elftools.elf.elffile import ELFFile
from gba_sdk_signatures import _apart, _line, entries

from decompnet import toolchains
from decompnet.consoles.gba import sdk_library
from decompnet.consoles.gba.third_party import MARKERS

LIBRARY = "GAX Sound Engine"
MARKER = next(m for m in MARKERS if m.name == LIBRARY)
MIN = 32  # bytes of a function that no linker writes, as for the other third-party libraries
CFLAGS = ("-mthumb-interwork", "-fprologue-bugfix", "-O2")  # what the 3.05A decompilation's scratches use
C_FILES, ASM_FILES = ("gax", "output", "speech", "sync", "tracker"), ("output_asm", "tracker_asm")
# names that say nothing of what a function does, which its authors gave to tell it from the next
PLACEHOLDER = re.compile(r"(?:Unknown|_internal)\d*$")
MAX_GAME = 40 << 20


def functions(elf: ELFFile, keep=lambda address: True):
    """gba_sdk_signatures._functions for what today's assembler writes: sized functions, Thumb by the address's low
    bit. GAX is C in Thumb and hand-written in ARM, in both decompilations."""
    for sym in elf.get_section_by_name(".symtab").iter_symbols():
        index, address = sym["st_shndx"], sym["st_value"]
        if sym["st_info"]["type"] != "STT_FUNC" or not sym["st_size"] or not isinstance(index, int) or not keep(address & ~1):
            continue
        start = (address & ~1) - (elf.get_section(index)["sh_addr"] if elf["e_type"] == "ET_EXEC" else 0)
        thumb = bool(address & 1)
        yield sym.name, index, start, start + sym["st_size"], thumb, thumb


def linked(elf: Path, map_file: Path):
    """The entries of the functions a built decompilation links from its lib/gax."""
    spans = [(int(at, 16), int(at, 16) + int(size, 16)) for at, size in re.findall(
        r"^ \.text\S*\s+0x([0-9a-f]+)\s+0x([0-9a-f]+)\s+\S*lib/gax/\S+\.o$", map_file.read_text(encoding="utf-8"), re.M)]
    if not spans:
        raise SystemExit(f"{map_file} links nothing from lib/gax")
    ours = partial(functions, keep=lambda address: any(lo <= address < hi for lo, hi in spans))
    return list(entries(elf.read_bytes(), functions=ours))


def compiled(source: Path):
    """The entries of the 3.05A decompilation's functions."""
    arm, agbcc = toolchains.ensure("arm-gnu") / "bin", toolchains.ensure("agbcc")
    run = partial(subprocess.run, check=True, timeout=60, capture_output=True)
    out = []
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        for path in sorted([*source.glob("include/**/*.h"), *source.glob("src/*.c")]):
            # written on Windows: `#include "gba\gba.h"`
            text = re.sub(r"^(\s*#\s*include.*)$", lambda m: m[1].replace("\\", "/"), path.read_text(encoding="utf-8"), flags=re.M)
            (copy := tmp / path.relative_to(source)).parent.mkdir(parents=True, exist_ok=True)
            copy.write_text(text, encoding="utf-8")
        for name in C_FILES:
            made = [tmp / f"{name}.{kind}" for kind in ("i", "s", "o")]
            run([arm / "arm-none-eabi-cpp", "-nostdinc", "-undef", "-I", agbcc / "include", "-I", tmp / "include",
                 tmp / "src" / f"{name}.c", "-o", made[0]])
            # a file with a function still in progress has errors, and agbcc writes the others all the same
            run([agbcc / "bin" / "agbcc", *CFLAGS, made[0], "-o", made[1]], check=False)
            run([arm / "arm-none-eabi-as", "-mcpu=arm7tdmi", "-o", made[2], made[1]])
            out += entries(made[2].read_bytes(), functions=functions)
        for name in ASM_FILES:
            run([arm / "arm-none-eabi-as", "-mcpu=arm7tdmi", "-o", tmp / "a.o", source / "asm" / f"{name}.s"])
            out += entries((tmp / "a.o").read_bytes(), functions=_labelled)
    return out


def _labelled(elf: ELFFile):
    """The ARM routines, which are bare labels: each runs to the next. `_end` marks where one that is copied to RAM
    stops, `_patch` a place in one."""
    section = elf.get_section_index(".text")
    labels = sorted((sym["st_value"], sym.name) for sym in elf.get_section_by_name(".symtab").iter_symbols()
                    if sym["st_shndx"] == section and re.match(r"GAX\w*(?<!_end)(?<!_patch)$", sym.name))
    for (at, name), (end, _) in zip(labels, [*labels[1:], (elf.get_section(section)["sh_size"], "")], strict=True):
        yield name, section, at, end, False, False


def _anchor(entry, code: bytes) -> tuple[int, bytes]:
    """The longest stretch of the body no linker writes (64 bytes are enough), to look for it by."""
    fields = [field[0] for field in entry[4]]
    at, end = max(zip([0, *(f + 4 for f in fields)], [*fields, len(code)], strict=True), key=lambda s: s[1] - s[0])
    return at, code[at:min(end, at + 64)]


def _holds(image: bytes, entry, anchor) -> bool:
    digest, size, _, _, fields = entry
    offset, needle = anchor
    at = image.find(needle)
    while at >= 0:
        body = image[max(at - offset, 0):at - offset + size]
        if (len(body) == size and hashlib.sha256(sdk_library.cleared(body, fields)).hexdigest() == digest
                and sdk_library._linked(body, fields)):
            return True
        at = image.find(needle, at + 1)
    return False


def _images(path: Path):
    if path.suffix.lower() == ".gba" and path.stat().st_size <= MAX_GAME:
        yield path.read_bytes()
    elif path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as archive:
            for info in archive.infolist():
                if info.filename.lower().endswith(".gba") and info.file_size <= MAX_GAME:
                    yield archive.read(info)


def look(bodies, path: Path) -> list[tuple[str, tuple[str, ...], list[int]]]:
    """(SHA-1, GAX versions, which bodies) of each game in one file."""
    try:
        return [(hashlib.sha1(image).hexdigest(), tuple(sorted({m["version"].decode() for m in MARKER.pattern.finditer(image)})),
                 [n for n, (entry, anchor) in enumerate(bodies) if _holds(image, entry, anchor)]) for image in _images(path)]
    except (OSError, zipfile.BadZipFile) as error:
        print(f"skipped: {path} ({error})")
        return []


def table(sources: list[tuple[str, list]], games: list[Path], jobs: int) -> list[str]:
    """`sources`: (what the header says of it, its entries), the first to name a body names it."""
    rows, bodies, named = {}, [], {}
    for _, found in sources:
        for entry, shape, code in found:
            if entry[1] - 4 * len(entry[4]) < MIN or PLACEHOLDER.search(entry[2]):
                continue
            if (first := named.setdefault(entry[:2], entry[2])) != entry[2]:
                print(f"{entry[2]} is {first} of the other source: kept under that name")
                continue
            if entry not in rows:
                rows[entry] = (shape, {LIBRARY})
                bodies.append((entry, _anchor(entry, code)))
    paths = sorted({p for folder in games for p in folder.rglob("*") if p.suffix.lower() in (".gba", ".zip")})
    seen, inside, outside, versions = set(), Counter(), Counter(), set()
    with ProcessPoolExecutor(jobs) if jobs > 1 else nullcontext() as pool:
        looked = pool.map(partial(look, bodies), paths, chunksize=8) if pool else map(partial(look, bodies), paths)
        for digest, gax, held in (game for found in looked for game in found):
            if digest in seen:
                continue
            seen.add(digest)
            versions.update(gax)
            (inside if gax else outside).update([*held, "games"])
    for n, (entry, _) in enumerate(bodies):
        if outside[n] or not inside[n]:
            print(f"left out: {entry[2]} ({entry[1]} bytes), "
                  + (f"in {outside[n]} games without GAX" if outside[n] else "in no game"))
            del rows[entry]
    kept = _apart(rows)
    lines = [f"# {LIBRARY} (Shin'en Multimedia), fingerprints by tools/gba_gax_signatures.py (hashes, sizes and names; "
             "no code). The names are those of community decompilations: " + "; ".join(said for said, _ in sources)
             + f". Every body is in at least one of {inside['games']} games with GAX's version text ({len(versions)} "
             f"versions) and in none of {outside['games']} without it",
             "# sha256\tsize\tname\tmade from\tlinked fields (offset:kind:reference:addend)\tlibraries"]
    return lines + [_line(entry, {LIBRARY}) for entry in sorted(kept, key=lambda e: (e[2], e[1], e[0]))]


def _said(checkout: Path, terms: str) -> str:
    """"github.com/someone/their-decomp 0123456789ab (its licence; its GAX)"."""
    git = partial(subprocess.run, check=True, capture_output=True, text=True, cwd=checkout)
    address = git(["git", "remote", "-v"]).stdout.split()[1].removeprefix("https://").removesuffix(".git")
    return f"{address} {git(['git', 'rev-parse', 'HEAD']).stdout[:12]} ({terms})"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--linked", type=Path, required=True, help="the 2.01D decompilation's built .elf, in its checkout")
    parser.add_argument("--linked-map", type=Path, required=True, help="the .map its linker wrote")
    parser.add_argument("--source", type=Path, required=True, help="a checkout of the 3.05A decompilation")
    parser.add_argument("--games", type=Path, nargs="+", required=True, help="folders of GBA games (.gba, .zip), read only")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--out", type=Path, default=sdk_library.GAX_TABLE)
    args = parser.parse_args()
    os.nice(10)
    lines = table([
        (_said(args.linked.parent, "GPL-3.0; GAX 2.01D"), linked(args.linked, args.linked_map)),
        (_said(args.source, "no licence stated; GAX 3.05A"), compiled(args.source)),
    ], args.games, args.jobs)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(lines) - 2} signatures written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
