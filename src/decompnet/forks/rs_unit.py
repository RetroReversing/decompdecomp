"""Measure fzurita's Rogue Squadron repository against the 1.0 cartridge (forks/wrapkit.py runs this in the project
folder, after the repository's C files are compiled).

The repository matches Rev A. Most of its functions are the same bytes in 1.0 but for where things are, so each
compiled function is looked for in the user's ROM with the linker's fields left out, and counts as found only if
what it refers to agrees with the rest of the game. Targets come from the built object for those, and from the ROM's
own bytes for the functions 1.0 compiles differently."""

import collections
import json
import shlex
import struct
import sys
from pathlib import Path

PLAN = Path(".decomp-wtf/rs.json")
DECOMP = Path("decomp")
ROM = Path("baserom.z64")
# The main code is loaded once, at this distance from its place in the cartridge (boot: 0x1000 -> 0x80000400).
MAIN = 0x80000400 - 0x1000
CODE_END = 0x180000
R_26, R_HI16, R_LO16 = 4, 5, 6
RELOC_NAMES = {2: "R_MIPS_32", R_26: "R_MIPS_26", R_HI16: "R_MIPS_HI16", R_LO16: "R_MIPS_LO16"}
JR_RA = 0x03E00008
# The files 1.0 compiled with other settings than Rev A's (found by trying each file with both compilers).
V10 = {
    "kmc_O2_uchar": (
        "main/musyx/runtime/hw_init main/musyx/runtime/seq"),
    "kmc_O3_uchar": (
        "main/audio/gsm_audio_decode main/gfx/coldtbl_tex main/gfx/dl_renderer main/gfx/rsp_othermode "
        "main/gfx/vi_fb_mode main/gfx/vi_ucode_slot main/io/heap main/libultra/__osSiRelAccess "
        "main/libultra/io/piacs main/math/math_lib main/musyx/runtime/s_3d main/musyx/runtime/s_data "
        "main/musyx/runtime/snd_fx_api main/musyx/runtime/snd_midictrl main/musyx/runtime/snd_service "
        "main/musyx/runtime/snd_volume_api main/musyx/runtime/stream_core main/musyx/runtime/synth "
        "main/musyx/runtime/synthvoice_2 main/sys/boot_flags main/sys/engine_boot main/sys/mode_launch "
        "main/sys/profiler main/sys/timer_thread"),
}


def signed(value: int) -> int:
    return (value & 0xFFFF) - 0x10000 if value & 0x8000 else value & 0xFFFF


def delayed(word: int) -> bool:
    """A jump or branch: the word after it is part of the function, even when it is a nop."""
    op = word >> 26
    return (op in (1, 2, 3, 4, 5, 6, 7, 20, 21, 22, 23) or (op == 0 and word & 0x3F in (8, 9))
            or (op == 17 and (word >> 21) & 31 == 8))


class Function:
    def __init__(self, unit: str, name: str, offset: int, words: list, relocs: dict):
        self.unit, self.name, self.offset, self.relocs = unit, name, offset, relocs  # relocs: {word: (type, symbol)}
        while len(words) > 1 and words[-1] == 0 and len(words) - 1 not in relocs and not delayed(words[-2]):
            words = words[:-1]  # padding up to the next file
        self.words = words
        self.masks = [0xFC000000 if relocs.get(i, (0,))[0] == R_26 else 0xFFFF0000 if i in relocs else 0xFFFFFFFF
                      for i in range(len(words))]
        self.rom: int | None = None  # where it is in the user's ROM, once found
        self.changed = False  # 1.0 has another constant here, which objdiff can't see: not listed

    def fits(self, image: list, at: int) -> bool:
        return 0 <= at <= len(image) - len(self.words) and all(
            image[at + i] & m == w & m for i, (w, m) in enumerate(zip(self.words, self.masks)))


class Unit:
    def __init__(self, name: str, source: str, functions: list, sections: dict, text: str = ".text", tables: set | None = None):
        self.name, self.source, self.functions, self.sections = name, source, functions, sections
        self.text = text  # the code's section: the repository names them after their place (.main.text1)
        self.tables = tables or set()  # (section, place) the linker fills in, as in a jump table

    @property
    def overlay(self) -> str:
        return self.name.split("/")[1]  # matching/<main|ovl0|...>/...


def read_object(path: Path, name: str, source: str) -> Unit:
    from elftools.elf.elffile import ELFFile

    with path.open("rb") as handle:
        elf = ELFFile(handle)
        sections = list(elf.iter_sections())
        symbols = elf.get_section_by_name(".symtab")
        text = next((i for i, s in enumerate(sections)
                     if s["sh_flags"] & 4 and s["sh_type"] == "SHT_PROGBITS" and s["sh_size"]), None)
        if text is None:
            return Unit(name, source, [], {})
        data = sections[text].data()
        words = list(struct.unpack(f">{len(data) // 4}I", data[:len(data) // 4 * 4]))
        relocs = {}
        for table in sections:
            if table["sh_type"] == "SHT_REL" and table["sh_info"] == text:
                for entry in table.iter_relocations():
                    symbol = symbols.get_symbol(entry["r_info_sym"])
                    label = symbol.name
                    if symbol["st_info"]["type"] == "STT_SECTION":
                        label = sections[symbol["st_shndx"]].name
                    relocs[entry["r_offset"] // 4] = (entry["r_info_type"], label)
        starts = sorted({s["st_value"]: s.name for s in symbols.iter_symbols()
                         if s["st_shndx"] == text and s.name and s["st_info"]["type"] == "STT_FUNC"}.items())
        functions = []
        for n, (start, label) in enumerate(starts):
            end = starts[n + 1][0] if n + 1 < len(starts) else len(data)
            first = start // 4
            functions.append(Function(name, label, start, words[first:end // 4],
                                      {i - first: v for i, v in relocs.items() if first <= i < end // 4}))
        others = {s.name: s.data() for s in sections
                  if s.name.startswith((".rodata", ".rdata", ".data")) and s["sh_type"] == "SHT_PROGBITS"}
        tables = {(sections[t["sh_info"]].name, entry["r_offset"]) for t in sections
                  if t["sh_type"] == "SHT_REL" and sections[t["sh_info"]].name in others for entry in t.iter_relocations()}
        return Unit(name, source, functions, others, sections[text].name, tables)


def locate(units: list, image: list) -> None:
    """Each function's place: the only one in the ROM, or the only one between its neighbours in the same file."""
    index = collections.defaultdict(list)
    for at, word in enumerate(image):
        index[word >> 26].append(at)
    several = []
    for unit in units:
        for function in unit.functions:
            anchor = next((i for i, m in enumerate(function.masks) if m == 0xFFFFFFFF and function.words[i]), 0)
            hits = [at - anchor for at in index[function.words[anchor] >> 26] if function.fits(image, at - anchor)]
            if len(hits) == 1:
                function.rom = hits[0]
            elif hits:
                several.append((unit, function, hits))
    taken = collections.Counter(f.rom for u in units for f in u.functions if f.rom is not None)
    for unit in units:
        for function in unit.functions:
            if function.rom is not None and taken[function.rom] > 1:
                function.rom = None  # two functions that look alike cannot both be there
    for unit, function, hits in several:
        n = unit.functions.index(function)
        before = next((f for f in reversed(unit.functions[:n]) if f.rom is not None), None)
        after = next((f for f in unit.functions[n + 1:] if f.rom is not None), None)
        if before is None and after is None:
            continue
        low = before.rom + len(before.words) if before else after.rom - 0x400
        high = after.rom if after else before.rom + len(before.words) + 0x400
        inside = [at for at in hits if low <= at and at + len(function.words) <= high]
        if len(inside) == 1:
            function.rom = inside[0]


def overlay_bases(units: list, image: list) -> dict:
    """{overlay: what to add to a ROM offset to get its address}, from the calls inside each overlay."""
    where = {f.name: (u.overlay, f.rom) for u in units for f in u.functions if f.rom is not None}
    votes = collections.defaultdict(collections.Counter)
    for unit in units:
        for function in unit.functions:
            if function.rom is None:
                continue
            for i, (kind, label) in function.relocs.items():
                if kind == R_26 and label in where and where[label][0] == unit.overlay != "main":
                    address = 0x80000000 | (image[function.rom + i] & 0x03FFFFFF) << 2
                    votes[unit.overlay][address - where[label][1] * 4] += 1
    return {"main": MAIN, **{overlay: count.most_common(1)[0][0] for overlay, count in votes.items()}}


def references(function: Function, image: list, base: int):
    """(symbol, the address the ROM implies for it, the reference's place in the function, the compiled addend)."""
    high: dict[str, tuple[int, int]] = {}  # symbol -> (compiled upper half, the ROM's)
    waiting = []
    for i in sorted(function.relocs):
        kind, label = function.relocs[i]
        built, real = function.words[i], image[function.rom + i]
        if kind == R_26:
            addend = (built & 0x03FFFFFF) << 2
            yield label, (0x80000000 | (real & 0x03FFFFFF) << 2) - (0 if label.startswith(".") else addend), i, addend
        elif kind == R_HI16:
            high[label] = (built & 0xFFFF, real & 0xFFFF)
            waiting.append(label)
        elif kind == R_LO16 and label in high:
            mine, theirs = high[label]
            addend = (mine << 16) + signed(built)
            yield label, ((theirs << 16) + signed(real) - addend) & 0xFFFFFFFF, i, addend & 0xFFFFFFFF


def holding(unit: Unit, offset: int) -> Function | None:
    """The file's function that has this place in its compiled code."""
    return next((f for f in unit.functions if f.offset <= offset < f.offset + 4 * len(f.words)), None)


def check(units: list, image: list, rom: bytes, bases: dict) -> dict:
    """Unfind the functions whose references disagree with the rest of the game; {symbol: address} of the rest."""
    for unit in units:
        if unit.overlay not in bases:
            for function in unit.functions:
                function.rom = None
    by_name = {f.name: f.rom * 4 + bases[u.overlay] for u in units for f in u.functions if f.rom is not None}
    votes = collections.defaultdict(collections.Counter)
    for unit in units:
        for function in unit.functions:
            if function.rom is not None:
                for label, address, _i, _addend in references(function, image, bases[unit.overlay]):
                    if not label.startswith("."):
                        votes[label][address] += 1
    names = {label: count.most_common(1)[0][0] for label, count in votes.items()}
    names.update(by_name)
    for unit in units:
        base = bases.get(unit.overlay)
        for function in unit.functions:
            if function.rom is None:
                continue
            start = function.rom * 4 + base
            for label, address, i, addend in references(function, image, base):
                if label == unit.text:  # a jump inside the function, or a call to another in the same file
                    if function.relocs[i][0] != R_26:  # (an address built in two halves: the section's, plus the addend)
                        address = (address + addend) & 0xFFFFFFFF
                    other = holding(unit, addend)
                    wrong = other is not None and (other is function or other.rom is not None) and (
                        address != (start if other is function else other.rom * 4 + base) + addend - other.offset)
                elif label.startswith("."):
                    data = unit.sections.get(label)  # a constant: its bytes must be there too
                    at = address + addend - base
                    wrong = (data is not None and function.relocs[i][0] == R_LO16 and 0 <= at <= len(rom) - 4
                             and label.startswith((".rodata", ".rdata"))
                             and (label, addend) not in unit.tables and len(data) >= addend + 4 and data[addend:addend + 4] != b"\0\0\0\0" and rom[at:at + 4] != data[addend:addend + 4])
                else:
                    wrong = names[label] != address
                if wrong:
                    function.changed = label.startswith((".rodata", ".rdata"))
                    function.rom = None
                    break
    return names


def returns_at(image: list, at: int, stop: int) -> int | None:
    """The word after the function at `at`: its first return that no branch before it jumps past."""
    furthest = at
    for i in range(at, stop - 1):
        word = image[i]
        op = word >> 26
        if op in (1, 4, 5, 6, 7, 20, 21, 22, 23) or (op == 17 and (word >> 21) & 31 == 8):
            furthest = max(furthest, i + 1 + signed(word))
        if word == JR_RA and i >= furthest:
            return i + 2
    return None


def split(image: list, start: int, stop: int, count: int) -> list | None:
    """[(start, end)] of exactly `count` functions between two found ones, or None."""
    found = []
    at = start
    while at < stop:
        if image[at] == 0:
            at += 1
            continue
        end = returns_at(image, at, stop)
        if end is None or end > stop or len(found) == count:
            return None
        found.append((at, end))
        at = end
    return found if len(found) == count else None


def bounded(units: list, image: list) -> dict:
    """{(unit, name): (start, end)} for the functions 1.0 compiles differently, where the found ones around them
    leave room for exactly that many."""
    out: dict[tuple[str, str], tuple[int, int]] = {}
    placed = sorted((f.rom, f.rom + len(f.words)) for u in units for f in u.functions if f.rom is not None)
    for unit in units:
        functions = unit.functions
        n = 0
        while n < len(functions):
            if functions[n].rom is not None:
                n += 1
                continue
            m = n
            while m < len(functions) and functions[m].rom is None:
                m += 1
            before = functions[n - 1] if n else None
            after = functions[m] if m < len(functions) else None
            # (a run at a file's edge has one side only: the neighbouring found function of any file)
            start = before.rom + len(before.words) if before else (
                max((end for _s, end in placed if after and end <= after.rom), default=None))
            stop = after.rom if after else min((s for s, _e in placed if start is not None and s >= start), default=None)
            if start is not None and stop is not None and start < stop:
                if spans := split(image, start, stop, m - n):
                    out.update({(unit.name, f.name): span for f, span in zip(functions[n:m], spans)})
            n = m
    return out


def listing(unit: Unit, image: list, spans: dict, bases: dict, called: dict) -> tuple[str, list, int]:
    """The unit's target as assembly, the functions in it, and how many of them are the compiled ones."""
    text = [".set noreorder", f'.section {unit.text}, "ax"']
    listed, found, at = [], 0, 0
    used = set()
    starts: dict[str, int] = {}  # where each function starts in the target
    size = 0
    for function in unit.functions:
        span = spans.get((unit.name, function.name))
        if function.rom is not None or span is not None:
            starts[function.name] = size
            size += 4 * (len(function.words) if function.rom is not None else span[1] - span[0])
    for function in unit.functions:
        span = spans.get((unit.name, function.name))
        if function.rom is None and span is None:
            continue
        base = bases[unit.overlay]
        text += [f".globl {function.name}", f".type {function.name}, @function", f"{function.name}:"]
        rows = []  # (word, relocation, expression)
        if function.rom is not None:
            found += 1
            for i, word in enumerate(function.words):
                kind, label = function.relocs.get(i, (0, ""))
                if label == unit.text:  # where the jump lands in the target, not in the compiled file
                    addend = (word & 0x03FFFFFF) << 2
                    other = holding(unit, addend)
                    offset = starts.get(other.name, at) + addend - other.offset if other else addend
                    word = (word & 0xFC000000) | (offset >> 2 & 0x03FFFFFF)
                if label.startswith("."):
                    used.add(label)
                rows.append((word, kind, label))
        else:
            rows = disassembled(image, span, base, at, called, unit.text)
        for word, kind, label in rows:
            if kind:
                text.append(f".reloc ., {RELOC_NAMES[kind]}, {label}")
            text.append(f".word 0x{word:08X}")
        text.append(f".size {function.name}, . - {function.name}")
        at += 4 * len(rows)
        listed.append(function.name)
    for label in sorted(used - {unit.text}):
        data = unit.sections.get(label)
        text.append(f'.section {label}, "{"aw" if label.startswith((".data", ".bss", ".sbss")) else "a"}"'
                    + (", @nobits" if data is None else ""))
        text += [f".byte {b}" for b in data] if data is not None else [".space 4"]
    return "\n".join(text) + "\n", listed, found


def disassembled(image: list, span: tuple, base: int, at: int, called: dict, code: str) -> list:
    """The ROM's function as (word, relocation, symbol): calls and address pairs name what is known to be there."""
    start, end = span
    rows = [(image[i], 0, "") for i in range(start, end)]
    address = start * 4 + base
    uppers: dict[int, int] = {}  # register -> the row of the lui that filled it
    for n, (word, _kind, _label) in enumerate(rows):
        op, rs, rt = word >> 26, (word >> 21) & 31, (word >> 16) & 31
        if op in (2, 3):
            goes = 0x80000000 | (word & 0x03FFFFFF) << 2
            inside = goes - address
            if op == 2 and 0 <= inside < 4 * len(rows):
                rows[n] = ((word & 0xFC000000) | ((at + inside) >> 2), R_26, code)
            else:
                rows[n] = (word & 0xFC000000, R_26, called.get(goes, f"func_{goes:08X}"))
        elif op == 15:  # lui
            uppers.pop(rt, None)
            if 0x8000 <= word & 0xFFFF < 0x8080:
                uppers[rt] = n
        elif rs in uppers and (op == 9 or op >= 32):
            upper = rows[uppers[rs]][0] & 0xFFFF
            goes = ((upper << 16) + signed(word)) & 0xFFFFFFFF
            label = called.get(goes, f"D_{goes:08X}")
            lui = rows[uppers[rs]][0]
            rows[uppers[rs]] = (lui & 0xFFFF0000, R_HI16, label)
            rows[n] = (word & 0xFFFF0000, R_LO16, label)
            if op == 9 and rt == rs:
                uppers.pop(rs)
        elif op in (9, 13, 32, 33, 35, 36, 37):
            uppers.pop(rt, None)
    return rows


def plan() -> None:
    units = []
    for unit in json.loads((DECOMP / "config/tu_map.json").read_text(encoding="utf-8"))["tus"]:
        stem = unit["src"].removeprefix("src/").removesuffix(".c")
        built = DECOMP / "build" / f"{stem}.o"
        if not built.is_file():
            raise SystemExit(f"The build made no object for {unit['src']}.")
        units.append(read_object(built, stem, f"{DECOMP}/{unit['src']}"))
    rom = ROM.read_bytes()
    image = list(struct.unpack(f">{CODE_END // 4}I", rom[:CODE_END]))
    locate(units, image)
    bases = overlay_bases(units, image)
    names = check(units, image, rom, bases)
    spans = bounded(units, image)
    for unit in units:
        for function in unit.functions:
            if function.changed:
                spans.pop((unit.name, function.name), None)
    called = {address: name for name, address in sorted(names.items(), reverse=True)}
    out, total, matched = [], 0, 0
    for unit in units:
        text, listed, found = listing(unit, image, spans, bases, called)
        total, matched = total + len(unit.functions), matched + found
        if not listed:
            continue
        target = DECOMP / "expected" / f"{unit.name}.o"
        assemble(target, text)
        out.append({"name": unit.name, "source": unit.source, "functions": len(listed),
                    "complete": found == len(unit.functions)})
    if matched < total // 4:
        raise SystemExit(f"Only {matched} of {total} functions are in your ROM: is it Rogue Squadron?")
    PLAN.parent.mkdir(parents=True, exist_ok=True)
    PLAN.write_text(json.dumps({"units": out}, indent=1), encoding="utf-8")
    listed = sum(u["functions"] for u in out)
    print(f"{matched} of the repository's {total} functions are your ROM's bytes, {listed - matched} more are listed "
          f"to work on, {total - listed} could not be placed")


def assemble(target: Path, text: str) -> None:
    import subprocess

    target.parent.mkdir(parents=True, exist_ok=True)
    source = target.with_suffix(".s")
    source.write_text(text, encoding="utf-8")
    gas = Path(".decomp-wtf/toolchain/binutils/usr/bin/mips-linux-gnu-as").resolve()
    done = subprocess.run([str(gas), "-EB", "-mips3", "-mabi=32", "-o", str(target), str(source)],
                          capture_output=True, text=True, timeout=600)
    if done.returncode:
        raise SystemExit(f"{source}: {done.stderr.strip()[-2000:]}")
    source.unlink()


def compile_as(variant: str, args: list) -> int:
    """The repository's compiler wrapper with the settings 1.0 was built with (V10 below names them)."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("wrap", "tools/sn64_cc_wrap.py")  # (make runs in decomp/)
    wrap = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrap)
    wrap.PROFILES[variant] = profile(wrap.PROFILES["gcc281_o2_asn64"], variant)
    sys.argv = ["sn64_cc_wrap.py", f"--profile={variant}", *(a for a in args if not a.startswith("--profile="))]
    return wrap.main()


def overrides() -> list[str]:
    """Makefile lines that give those files their settings."""
    me = f"{shlex.quote(sys.executable)} -B {shlex.quote(str(Path(__file__).resolve()))}"
    return [f"$(BUILD)/matching/{name}.o: override CC_WRAP = {me} cc {variant}"
            for variant, names in V10.items() for name in names.split()]


def profile(like: dict, variant: str) -> dict:
    """A wrapper profile from a name such as "kmc_O3" or "gcc281_O2_split_nofix_uchar"."""
    compiler, level, *options = variant.split("_")
    flags = [f"-{level}", "-mips2"]
    flags += ["-msplit-addresses"] if "split" in options else []
    flags += ["-mno-fix4300"] if "nofix" in options else []
    flags += ["-funsigned-char"] if "uchar" in options else []
    return dict(like, cc=compiler, cc_flags=flags, gas_flags=["-O0"])


if __name__ == "__main__":
    if sys.argv[1:2] == ["cc"]:
        raise SystemExit(compile_as(sys.argv[2], sys.argv[3:]))
    plan()
