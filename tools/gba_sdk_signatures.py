"""Write the GBA's built-in SDK fingerprints from the user's own copy of Nintendo's AGB SDK and agbcc's libraries.

    uv run python tools/gba_sdk_signatures.py "<NINTENDO Game Boy Advance SDK 3.0>" --agbcc "<folder with libgcc.a, libc.a>"

The table (src/decompnet/consoles/gba/sdk_signatures.tsv) lets an import and Check again tell the SDK's functions in a
game without anybody having the SDK: like the N64's tables it holds hashes, sizes, names and the library each came
from, never code. consoles/gba/sdk_library.py reads it and says what a match proves. The SDK is only read: nothing of
it is copied or run, and its libraries are parsed here (ar and ELF).

What is read:
- the libraries a game links: lib/*.a (BIOS calls, backup memory, infrared, the debugger's print), the music player
  (MusicPlayerAGB2000/mp2000/m4aLib*.o), and the modules the SDK's samples give a game to build in (MODULES);
- the programs its samples and demos were linked into (.elf). They hold the compiler's runtime, which the SDK has no
  archive of (libgcc's 64-bit and floating-point helpers, newlib's memcpy: every function no object of the SDK
  defines), and other builds of the libraries: two demos have an older music player;
- agbcc's libgcc.a and libc.a, for the runtime no sample links (__udivdi3, memset, strlen). They are in the lib folder
  of an installed agbcc (its Linux release, pinned in toolchains.toml, or tools/agbcc/lib of a decomp that built it; the
  Mac install here leaves them out). libgcc is GPL-2 with the exception for programs linked with it, libc is newlib's
  (its licences are in agbcc's libc/COPYING.NEWLIB): only names, sizes and hashes of their functions are kept.

A function's digest is of its whole body as a linker leaves it. The fields a linker writes are cleared and listed
(offset, kind, which reference, addend), and nothing else: for an object they are its relocations (a call within its own
section has the same bytes in every game, so assembly keeps it, as a linker leaves it; in C it's cleared too, or another
release of the library, its functions moved apart, would go unknown); for a linked program the calls that leave
the function and the literal-pool words that point into the program. What is too short to be told from a game's own code
is left out (MIN_C, MIN_ASM, MIN_LIBC), and so are functions that differ only in what they refer to (`_apart`).

Those that are left out can still be told by their place: an `object` line is the code of one whole object that has
some, with the same fields cleared (`whole`), and where each of its functions lies.
"""

from __future__ import annotations

import argparse
import hashlib
import re
from collections import defaultdict
from io import BytesIO
from pathlib import Path

import capstone
from elftools.common.exceptions import ELFError
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection

from decompnet.app.twins import _ar_members
from decompnet.arch.arm import R_ARM_ABS32, R_ARM_PC24, R_ARM_THM_CALL, arm_b_dest, thumb_bl_dest
from decompnet.consoles.gba import libgcc, sdk_library
from decompnet.consoles.gba.sdk_library import ABS, ARM, THUMB

OUT = Path(sdk_library.TABLE)
MUSIC = "MusicPlayerAGB2000/mp2000"
# the samples' modules a game builds in as they are; a sample's own main.c is an example, not library code
MODULES = ("MultiSio", "MultiSioAsm", "MultiBoot", "Sio32MultiLoad")
# assembly entry points without a function type (crt0's interrupt dispatcher, the serial module's fast paths)
ASM_LABELS = ("intr_main", "MultiSioRecvBufChange", "MultiSioIntr")
MIN_C = 32  # bytes that aren't cleared; the N64's signatures have the same floor
MIN_LIBC = 48  # libc's small ones are loops anybody writes: mbstowcs is a copy loop of 32 bytes
MIN_OBJECT = 48  # a whole object's bytes that aren't cleared
MIN_ASM = 16  # hand-written bodies, unless they call the BIOS: the call's number tells a stub
# bodies a release of the SDK this one isn't gives another function too (seen in games whose symbols are known), so
# only their place tells them: its Flash library's VerifyFlashSector_Core is VerifySram_Core's code
ELSEWHERE = ("VerifySram_Core",)
# fp-bit.c is compiled twice, for double and for float, and calls this static function the same both times (its other
# helpers have a name each): one game links both, and two functions can't share a name, so each gets its __pack's suffix
FP_BIT = "_fpadd_parts"
R_ARM_V4BX = 40  # a newer assembler's mark on each `bx`: the linker changes nothing there for this processor
STT_ARM_TFUNC = "STT_LOPROC"  # the period tools' type for a Thumb function


def _functions(elf: ELFFile):
    """(name, section index, start, end, Thumb, sized) of every function. The SDK's assembly gives no sizes: its
    functions run to the next one, or to the section's end."""
    table = elf.get_section_by_name(".symtab")
    entries = []
    symbols = {sym.name for sym in table.iter_symbols()} if table is not None else set()
    precision = "_d" if "__pack_d" in symbols else "_f" if "__pack_f" in symbols else ""
    for sym in table.iter_symbols() if table is not None else ():
        index, kind = sym["st_shndx"], sym["st_info"]["type"]
        if not isinstance(index, int) or not elf.get_section(index)["sh_flags"] & 4 or not sym.name:
            continue
        if kind in (STT_ARM_TFUNC, "STT_FUNC") or sym["st_info"]["bind"] == "STB_GLOBAL" and kind == "STT_NOTYPE":
            section = elf.get_section(index)
            start = (sym["st_value"] & ~1) - (section["sh_addr"] if elf["e_type"] == "ET_EXEC" else 0)
            entries.append((sym.name, index, start, sym["st_size"], kind))
    for name, index, start, size, kind in entries:
        if kind == "STT_NOTYPE" and name not in ASM_LABELS:
            continue
        end = start + size if size else min((s for _, i, s, _, _ in entries if i == index and s > start),
                                            default=elf.get_section(index)["sh_size"])
        yield name + precision if name == FP_BIT else name, index, start, end, kind == STT_ARM_TFUNC, bool(size)


def _pool(code: bytes, thumb: bool) -> set[int]:
    """Offsets of the literal-pool words the code loads."""
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB if thumb else capstone.CS_MODE_ARM)
    md.detail, md.skipdata = True, True
    out = set()
    for ins in md.disasm(code, 0):
        for op in ins.operands if ins.id else ():
            if op.type == capstone.arm.ARM_OP_MEM and op.mem.base == capstone.arm.ARM_REG_PC and not op.mem.index:
                out.add(((ins.address + 4) & ~3 if thumb else ins.address + 8) + op.mem.disp)
    return out


def _calls_out(code: bytes, thumb: bool, pool: set[int]):
    """(offset, destination) of each call that leaves the function, both from its start."""
    at = 0
    while at + 4 <= len(code):
        if at in pool or thumb and at + 2 in pool:
            dest = None
        elif thumb:
            dest = thumb_bl_dest(code, at, at)
        else:
            dest = arm_b_dest(code, at, at) if code[at + 3] & 0x0F == 0x0B else None
        if dest is None:
            at += 2 if thumb else 4
            continue
        dest = (dest + 0x80000000 & 0xFFFFFFFF) - 0x80000000
        if not 0 <= dest < len(code):
            yield at, dest
        at += 4


def _object_fields(elf: ELFFile, index: int, start: int, code: bytearray, thumb: bool) -> tuple[list, list]:
    """The body's relocations as [(offset, kind, reference, addend)], and those of calls within the section, which are
    filled in as a linker does."""
    out, inside = [], []
    for section in elf.iter_sections():
        if not isinstance(section, RelocationSection) or section["sh_info"] != index:
            continue
        symbols = elf.get_section(section["sh_link"])
        for rel in section.iter_relocations():
            at = rel["r_offset"] - start
            if not 0 <= at < len(code):
                continue
            sym, kind = symbols.get_symbol(rel["r_info_sym"]), rel["r_info_type"]
            if kind == R_ARM_V4BX:
                continue
            defined = isinstance(sym["st_shndx"], int)
            reference = ("section", sym["st_shndx"]) if defined else ("symbol", sym.name)
            base = sym["st_value"] & ~1 if defined else 0
            if kind == R_ARM_ABS32:
                addend = int.from_bytes(code[at:at + 4], "little") + base
                if reference == ("section", index) and start <= addend & ~1 < start + len(code):
                    reference, addend = "itself", addend - start  # its jump table: places a fixed distance apart
                elif defined:
                    reference, addend = (*reference, addend), 0  # data another release may keep elsewhere
                out.append((at, ABS, reference, addend))
                continue
            if kind == R_ARM_THM_CALL:
                addend, short = thumb_bl_dest(code, at, 0), THUMB  # (from the branch's own address: its -4 undone)
            elif kind == R_ARM_PC24:
                addend, short = arm_b_dest(code, at, 0), ARM
            else:
                raise ValueError(f"relocation type {kind} at 0x{rel['r_offset']:X}")
            if addend is None:
                raise ValueError(f"no branch at 0x{rel['r_offset']:X}")
            addend = (addend + 0x80000000 & 0xFFFFFFFF) - 0x80000000 + base
            if reference == ("section", index):
                sdk_library.write_branch(code, at, short, addend - rel["r_offset"])
                inside.append((at, short, ("inside", addend), 0))
            else:
                out.append((at, short, reference, addend))
    # the period assembler wrote most calls within the section itself and left no relocation for them
    seen = {at for at, *_ in out + inside}
    inside += [(at, THUMB if thumb else ARM, ("inside", start + dest), 0)
               for at, dest in _calls_out(bytes(code), thumb, _pool(bytes(code), thumb)) if at not in seen]
    return out, inside


def _linked_fields(elf: ELFFile, index: int, start: int, code: bytearray, thumb: bool) -> list[tuple[int, str, object, int]]:
    """The same for a linked program, which has no relocations: calls out of the function, and pool words that hold an
    address of the program. A constant that only looks like an address (0x03FFFFFF) lies in no section and stays."""
    spans = [(s["sh_addr"], s["sh_addr"] + s["sh_size"]) for s in elf.iter_sections() if s["sh_flags"] & 2 and s["sh_size"]]
    pool = {at for at in _pool(bytes(code), thumb) if 0 <= at <= len(code) - 4}
    base = elf.get_section(index)["sh_addr"] + start
    out = [(at, ABS, value, 0) for at in sorted(pool)
           if any(lo <= (value := int.from_bytes(code[at:at + 4], "little")) < hi for lo, hi in spans)]
    out += [(at, THUMB if thumb else ARM, base + dest, 0) for at, dest in _calls_out(bytes(code), thumb, pool)]
    return sorted(out)


def _entry(name, code: bytearray, fields, inside, thumb, from_c):
    """((digest, size, name, "c" or "asm", fields), shape), or None for a body too short to tell anything. The shape is
    the digest with every reference cleared, the calls within the section too."""
    if not from_c and len(code) % 4 == 0 and bytes(code[-2:]) in sdk_library.PADDING[1:] \
            and not any(at + 4 >= len(code) for at in {*_pool(bytes(code), thumb), *(field[0] for field in fields)}):
        del code[-2:]  # the assembler's alignment, which a split may or may not keep
    if from_c:
        fields, inside = [*fields, *inside], []
    numbers: dict[object, int] = {}
    packed = []
    for at, kind, reference, addend in sorted(fields, key=lambda f: f[0]):
        if at + 4 > len(code):
            raise ValueError("a relocation runs past the function")
        packed.append((at, kind, numbers.setdefault(reference, len(numbers)), addend))
    kept = len(code) - 4 * len(packed)
    bios = thumb and any(code[at + 1] == 0xDF for at in range(0, min(len(code), 16) - 1, 2))
    if kept < (MIN_C if from_c or packed else MIN_ASM) and not (bios and not packed):
        return None
    digest = hashlib.sha256(sdk_library.cleared(bytes(code), packed)).hexdigest()
    shape = hashlib.sha256(sdk_library.cleared(bytes(code), [*packed, *inside])).hexdigest()
    return (digest, len(code), name, "c" if from_c else "asm", tuple(packed)), shape


def entries(data: bytes, *, skip=frozenset(), functions=_functions):
    """(entry, shape, bytes) of each function of one object or linked program, less those named in `skip`. `functions`
    reads them, for objects that mark theirs in another way."""
    elf = ELFFile(BytesIO(data))
    linked = elf["e_type"] == "ET_EXEC"
    for name, index, start, end, thumb, from_c in functions(elf):
        if name in skip or name.startswith((".", "$")):
            continue
        code = bytearray(elf.get_section(index).data()[start:end])
        fields, inside = ((_linked_fields(elf, index, start, code, thumb), []) if linked else
                          _object_fields(elf, index, start, code, thumb))
        if entry := _entry(name, code, fields, inside, thumb, from_c):
            yield *entry, bytes(code)


def whole(data: bytes, known, functions=_functions) -> tuple | None:
    """(digest, size, fields, members) of an object's code, or None when no function of it needs its place to be told
    (`known`: the names the table can tell by themselves) or none can be told without it."""
    elf = ELFFile(BytesIO(data))
    functions = sorted((f for f in functions(elf) if not f[0].startswith((".", "$"))), key=lambda f: f[2])
    if len(functions) < 2 or len({f[1] for f in functions}) != 1 or len({f[4] for f in functions}) != 1:
        return None
    names = [f[0] for f in functions]
    if len(set(names)) != len(names) or any(a[3] > b[2] for a, b in zip(functions, functions[1:], strict=False)):
        return None  # two names for one place
    if all(name in known for name in names) or not any(name in known for name in names):
        return None
    index, thumb, end = functions[0][1], functions[0][4], functions[-1][3]
    code = bytearray(elf.get_section(index).data()[:end])
    fields, _ = _object_fields(elf, index, 0, code, thumb)
    numbers: dict[object, int] = {}
    packed = tuple((at, kind, numbers.setdefault(reference, len(numbers)), addend)
                   for at, kind, reference, addend in sorted(fields, key=lambda f: f[0]))
    if len(code) - 4 * len(packed) < MIN_OBJECT:
        return None
    return (hashlib.sha256(sdk_library.cleared(bytes(code), packed)).hexdigest(), len(code), packed,
            tuple((name, start, stop - start, "c" if from_c else "asm") for name, _, start, stop, _, from_c in functions))


def _symbols(data: bytes) -> set[str]:
    return {f[0] for f in _functions(ELFFile(BytesIO(data)))}


def _objects(path: Path) -> list[bytes]:
    data = path.read_bytes()
    return _ar_members(data) if data.startswith(b"!<arch>\n") else [data]


def _readable(path: Path) -> list[bytes]:
    out = []
    for member in _objects(path):
        try:
            ELFFile(BytesIO(member))
        except ELFError:
            continue  # an archive's symbol table
        out.append(member)
    return out


def sources(root: Path) -> list[tuple[str, Path]]:
    """(library, file) of the SDK's own libraries, the music player and the samples' modules."""
    found = [(p.stem, p) for p in sorted((root / "lib").glob("*.a"))]
    found += [(p.stem, p) for p in sorted((root / MUSIC).glob("m4aLib*.o"))]
    found += [("mp2000/crt0", root / MUSIC / "crt0.o")]  # the startup code of a game made from the music player's folder
    samples = root / "src" / "samples"
    found += [(f"{p.parent.name}/{p.stem}", p) for p in sorted(samples.glob("*/*.o"))
              if p.stem in MODULES or p.stem.startswith("crt0")]
    return found


def _apart(rows: dict[tuple, tuple[str, set[str]]]) -> set[tuple]:
    """The entries that name one function for sure. Two names for one digest are no identity (ReadFlash_Core and
    ReadSram_Core are the same code), but a BIOS stub is its library's: the music player only wraps the same calls. Nor
    is a body whose cleared fields hide what tells it from another: m4aSongNumStop and m4aSongNumContinue differ only
    in the function they call, and one demo's Stop was taken for the other's Continue."""
    names, shapes = defaultdict(set), defaultdict(set)
    for (digest, size, name, _, fields), (shape, libraries) in rows.items():
        names[digest, size].add((name, "libagbsyscall" in libraries))
        shapes[shape, size].add(name)
    kept = set()
    for entry, (shape, libraries) in rows.items():
        digest, size, name, _, fields = entry
        same = names[digest, size]
        stub = [n for n, bios in same if bios]
        if len(same) > 1 and stub != [name] or fields and len(shapes[shape, size]) > 1:
            print(f"left out: {name} ({size} bytes), the same but for its references as "
                  f"{', '.join(sorted((shapes[shape, size] | {n for n, _ in same}) - {name}))}")
        else:
            kept.add(entry)
    return kept


def _packed(fields) -> str:
    return ",".join(f"{at}:{short}:{ref}:{addend}" for at, short, ref, addend in fields) or "-"


def _line(entry: tuple, libraries: set[str]) -> str:
    digest, size, name, kind, fields = entry
    return f"{digest}\t{size}\t{name}\t{kind}\t{_packed(fields)}\t{','.join(sorted(libraries))}"


def _object_line(found: tuple, libraries: set[str]) -> str:
    digest, size, fields, members = found
    listed = ",".join(f"{name}:{at}:{length}:{made}" for name, at, length, made in members)
    return f"{sdk_library.OBJECT}{digest}\t{size}\t{_packed(fields)}\t{listed}\t{','.join(sorted(libraries))}"


def table(root: Path, version: str, agbcc: Path) -> list[str]:
    rows: dict[tuple, tuple[str, set[str]]] = {}
    used, library_names = {}, set()
    for library, path in sources(root):
        used[library] = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
        for member in _readable(path):
            library_names |= _symbols(member)
            for entry, shape, _ in entries(member):
                rows.setdefault(entry, (shape, set()))[1].add(library)
    told = sdk_library.parse(_line(entry, libraries) for entry, (_, libraries) in rows.items())
    # what the linked programs have that no object of the SDK does is the compiler's runtime (its divisions are told by
    # libgcc.py, and its `bx rN` thunks, too short here, by split.call_via)
    own = {name for path in root.rglob("*") if path.suffix.lower() in (".a", ".o") for m in _readable(path)
           for name in _symbols(m)}
    divisions = {name for name, *_ in libgcc._ROUTINES}
    linked: dict[tuple, tuple[str, set[str]]] = {}
    for path in sorted((root / "src").rglob("*.elf")):
        for entry, shape, code in entries(path.read_bytes(), skip=(own - library_names) | divisions):
            if entry[2] not in own:
                linked.setdefault(entry, (shape, set()))[1].add(sdk_library.COMPILER)
            elif not any(name == entry[2] for name, _, _, _ in sdk_library.found(told, code)):  # another build of it
                linked.setdefault(entry, (shape, set()))[1].add(f"linked in {path.stem}")
    for file in ("libgcc.a", "libc.a"):
        used[f"agbcc {file}"] = hashlib.sha256((agbcc / file).read_bytes()).hexdigest()[:12]
        for member in _readable(agbcc / file):
            for entry, shape, _ in entries(member, skip=divisions):
                if file == "libgcc.a" or entry[1] - 4 * len(entry[4]) >= MIN_LIBC:
                    linked.setdefault(entry, (shape, set()))[1].add(sdk_library.COMPILER)
    kept = {entry for entry in _apart(rows | linked) if entry[2] not in ELSEWHERE}
    # a name is known only if each body with that name was kept: another release's lookalike may be another function
    seen = {entry[2] for entry in kept}
    known = seen | {f"_call_via_r{n}" for n in range(10)} | divisions
    objects: dict[tuple, set[str]] = defaultdict(set)
    for library, path in [*sources(root), *((sdk_library.COMPILER, agbcc / file) for file in ("libgcc.a", "libc.a"))]:
        for member in _readable(path):
            if found := whole(member, known):
                objects[found].add(library)
    bodies = defaultdict(set)
    for found in objects:
        bodies[found[:2]].add(tuple(name for name, *_ in found[3]))
    objects = {found: libraries for found, libraries in objects.items() if len(bodies[found[:2]]) == 1}
    lines = [f"# AGB SDK {version}, fingerprints by tools/gba_sdk_signatures.py (hashes, sizes and names; no code): "
             + "; ".join(f"{library} sha256:{digest}" for library, digest in sorted(used.items())),
             "# sha256\tsize\tname\tmade from\tlinked fields (offset:kind:reference:addend)\tlibraries"]
    for part in (rows, linked):
        lines += [_line(entry, libraries) for entry, (_, libraries) in sorted(part.items(), key=lambda r: (r[0][2], *r[0]))
                  if entry in kept]
    lines.append("# object\tsha256\tsize\tlinked fields\tfunctions (name:offset:size:made from)\tlibraries")
    lines += [_object_line(found, libraries) for found, libraries in sorted(objects.items(), key=lambda o: (o[0][3], o[0]))]
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("sdk", type=Path, help="the SDK's folder (the one with lib, include and MusicPlayerAGB2000)")
    parser.add_argument("--agbcc", type=Path, required=True, help="the folder with agbcc's libgcc.a and libc.a")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    version = re.search(r"(\d+\.\d+)\D*$", args.sdk.resolve().name)
    if not (args.sdk / "lib").is_dir() or not version:
        raise SystemExit(f"{args.sdk}: choose the SDK's own folder, named for its version (\"... SDK 3.0\"), with lib in it")
    if not all((args.agbcc / file).is_file() for file in ("libgcc.a", "libc.a")):
        raise SystemExit(f"{args.agbcc}: no libgcc.a and libc.a there; choose the lib folder of an agbcc release or build")
    lines = table(args.sdk.resolve(), version[1], args.agbcc)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(lines) - 3} signatures written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
