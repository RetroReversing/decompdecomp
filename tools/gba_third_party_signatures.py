"""Write the fingerprints of the third-party GBA libraries whose source is published.

    uv run python tools/gba_third_party_signatures.py --krawall <folder with mixer_func.S> --maxmod <its source folder>

The table (src/decompnet/consoles/gba/third_party_signatures.tsv) has the format of the SDK's, which
tools/gba_sdk_signatures.py explains: hashes of whole bodies, sizes, names, and the fields a linker writes. No code.

Only assembly is read. An assembler gives the same bytes whatever its version, so the library's source gives what every
game has; its C depends on the compiler the library was built with, and is left out:
- Krawall (Sebastian Kienzl, LGPL-2.1-or-later, github.com/sebknzl/krawall): mixer_func.S, the mixer. The rest of its
  assembly differs between the published version and the one games have, and its C needs GCC 3.0.2.
- Maxmod (Mukunda Johnson, ISC licence, maxmod.org): the GBA half, all assembly (source/*.s, source_gba/*.s).

Nothing here comes from a game. A library nobody published has no place in this table: its bytes can only be read from
games, as GAX's are, which has a table and a tool of its own (gba_gax_signatures.py).
"""

from __future__ import annotations

import argparse
import hashlib
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path

from elftools.elf.elffile import ELFFile
from gba_sdk_signatures import _apart, _line, _object_line, entries, whole

from decompnet import toolchains
from decompnet.consoles.gba import sdk_library

MIN = 32  # bytes of a function that no linker writes
KRAWALL = ("mixer_func.S",)
MAXMOD = ("source/mm_effect.s", "source/mm_main.s", "source/mm_mas.s", "source/mm_mas_arm.s",
          "source_gba/mm_init_default.s", "source_gba/mm_main_gba.s", "source_gba/mm_mixer_gba.s")


def functions(elf: ELFFile):
    """gba_sdk_signatures._functions for what today's assembler writes: `$a`, `$t` and `$d` marks say what each stretch
    of a section is. A function starts at a label that is global or marked as one, and ends at the next or where the
    section's last bytes that aren't zero do (a mixer keeps its tables' room after its code)."""
    marks, labels = defaultdict(list), defaultdict(dict)
    for sym in elf.get_section_by_name(".symtab").iter_symbols():
        index = sym["st_shndx"]
        if not isinstance(index, int) or not elf.get_section(index)["sh_flags"] & 4 or not sym.name:
            continue
        kind, at = sym["st_info"]["type"], sym["st_value"] & ~1
        if sym.name[:2] in ("$a", "$t", "$d"):
            marks[index].append((at, sym.name[1]))
        elif not sym.name.startswith((".", "$")) and (kind == "STT_FUNC" or sym["st_info"]["bind"] == "STB_GLOBAL"):
            labels[index].setdefault(at, sym.name)
    for index, found in labels.items():
        code = elf.get_section(index).data()
        last = max((rel["r_offset"] + 4 for section in elf.iter_sections() if section["sh_type"] == "SHT_REL"
                    and section["sh_info"] == index for rel in section.iter_relocations()), default=0)
        end = max(last, len(code.rstrip(b"\0")) + 3 & ~3)
        starts = sorted(at for at in found if at < end)
        for at, after in zip(starts, [*starts[1:], end], strict=True):
            mark = max((m for m in marks[index] if m[0] <= at), default=(0, "d"))[1]
            if mark != "d":
                yield found[at], index, at, after, mark == "t", False


def assemble(source: Path, includes: list[Path]) -> bytes:
    gcc = toolchains.ensure("arm-gnu") / "bin" / "arm-none-eabi-gcc"
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "out.o"
        subprocess.run([str(gcc), "-c", "-x", "assembler-with-cpp",
                        "-mcpu=arm7tdmi", "-mthumb-interwork", "-DSYS_GBA=1", *(f"-I{i}" for i in includes),
                        str(source), "-o", str(out)], check=True, timeout=60)
        return out.read_bytes()


def table(krawall: Path, maxmod: Path) -> list[str]:
    rows, used, objects = {}, {}, []
    sources = [("Krawall", krawall / file, []) for file in KRAWALL]
    sources += [("Maxmod", maxmod / file, [maxmod / "asm_include", maxmod / "include"]) for file in MAXMOD]
    for library, path, includes in sources:
        used[f"{library} {path.name}"] = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
        data = assemble(path, includes)
        objects.append((library, data))
        for entry, shape, _ in entries(data, functions=functions):
            rows.setdefault(entry, (shape, set()))[1].add(library)
    # stricter than for the SDK's assembly: a player's 16-byte setters could be a game's own, so only their place in
    # the whole object tells those
    kept = {entry for entry in _apart(rows) if entry[1] - 4 * len(entry[4]) >= MIN}
    known = {entry[2] for entry in kept}
    lines = ["# Third-party GBA libraries with published source, fingerprints by tools/gba_third_party_signatures.py "
             "(hashes, sizes and names; no code): Krawall (LGPL-2.1-or-later), Maxmod (ISC); "
             + "; ".join(f"{file} sha256:{digest}" for file, digest in used.items()),
             "# sha256\tsize\tname\tmade from\tlinked fields (offset:kind:reference:addend)\tlibraries"]
    lines += [_line(entry, libraries) for entry, (_, libraries) in sorted(rows.items(), key=lambda r: (*sorted(r[1][1]), r[0][2]))
              if entry in kept]
    lines.append("# object\tsha256\tsize\tlinked fields\tfunctions (name:offset:size:made from)\tlibraries")
    lines += [_object_line(found, {library}) for library, data in objects if (found := whole(data, known, functions))]
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--krawall", type=Path, required=True, help="the folder with Krawall's mixer_func.S")
    parser.add_argument("--maxmod", type=Path, required=True, help="Maxmod's folder (with source, source_gba and asm_include)")
    parser.add_argument("--out", type=Path, default=sdk_library.THIRD_PARTY_TABLE)
    args = parser.parse_args()
    lines = table(args.krawall, args.maxmod)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(lines) - 3} signatures written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
