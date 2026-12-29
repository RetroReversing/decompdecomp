"""`%hi/%lo` annotations for the listing of a MIPS function recovered after the split.

Such a function (`found_after_split`: code splat missed) is written from its raw words, so every global it reads is
two numbers (`lui $t6, 0x800F` / `lhu $t6, -0x7790($t6)`). m2c then drafts `*(u16 *)0x800E8870`, which the compiler
does not address the way it addresses a global. spimdisasm's own analysis pairs the halves, as the split would have.
Only the listing changes: the target keeps its bytes and relocations, and the judge already shows a candidate's
`D_` pairs as the numbers they link to (match._raw_literal_words)."""
import json
import re

_LINE = re.compile(r"^(\s*/\*[^*\n]*?\b([0-9A-F]{8}) ([0-9A-F]{8})\s*\*/\s+\S+[^\n]*?)$", re.M)
_HI = re.compile(r"(\blui\s+\$\w+,\s*)(?:0x[0-9A-Fa-f]+|\d+)(?=\s*$)")
_LO = re.compile(r"-?(?:0x[0-9A-Fa-f]+|\d+)(?=\(\$\w+\)\s*$)|-?(?:0x[0-9A-Fa-f]+|\d+)(?=\s*$)")
# RDRAM through KSEG0, above the exception vectors: a flag like 0x80000000 is a number, not an address
_RAM = range(0x80000400, 0x80800000)


def _pairs(words: list[int], vram: int) -> tuple[dict[int, int], dict[int, int]]:
    """({offset of a lui: address}, {offset of its low half: address})."""
    import rabbitizer
    import spimdisasm

    instructions = [rabbitizer.Instruction(word, vram + i * 4) for i, word in enumerate(words)]
    function = spimdisasm.mips.symbols.SymbolFunction(
        spimdisasm.common.Context(), 0, len(words) * 4, 0, vram, instructions, 0, None)
    function.analyze()
    found = function.instrAnalyzer
    return dict(found.symbolHiInstrOffset), dict(found.symbolLoInstrOffset)


def _recovered(fn) -> bool:
    """Whether `fn` was recovered after the split and is not a loader's module (there the loader's own relocation
    table says what is an address, and any other pair really is a number)."""
    meta = json.loads(fn["meta"] or "{}")
    return bool(meta.get("found_after_split")) and "uso" not in meta


def named(asm: str, fn, name_at, *, big_endian: bool = True) -> str:
    """The listing of `fn` (a function row) with each address pair written `%hi(symbol)` / `%lo(symbol)`. Any other
    function's listing, and one that already says `%hi` or `%lo`, is left alone. `name_at(address)`: (the symbol
    holding it, how far into it)."""
    if "%hi(" in asm or "%lo(" in asm or "lui" not in asm or not _recovered(fn):
        return asm
    target, vram = fn["target"], fn["vram"]
    if not target or vram is None:
        return asm
    order = "big" if big_endian else "little"
    words = [int.from_bytes(target[i:i + 4], order) for i in range(0, len(target) - 3, 4)]
    high, low = _pairs(words, vram)
    wanted = {vram + at: ("hi", address) for at, address in high.items() if address in _RAM}
    wanted.update({vram + at: ("lo", address) for at, address in low.items() if address in _RAM})
    if not wanted:
        return asm

    def annotate(line: re.Match) -> str:
        address = int(line[2], 16)
        hit = wanted.get(address)
        if hit is None or int(line[3], 16) != words[(address - vram) // 4]:
            return line[1]
        kind, pointed = hit
        name, into = name_at(pointed)
        symbol = f"%{kind}({name}{f' + 0x{into:X}' if into else ''})"
        if kind == "hi":
            return _HI.sub(lambda m: m[1] + symbol, line[1])
        return _LO.sub(lambda _: symbol, line[1], count=1)

    return _LINE.sub(annotate, asm)
