"""A writable section of the candidate's object is linked at one address, so every datum in it must agree on that address.

The judge used to place each `section+offset` on its own. A search repair turned five `extern` globals into function
statics of the same names, declared in another order than the game keeps them: each name resolved to its own global,
so a program that read two of them in exchanged roles scored 0, although no placement of `.sbss` gives the addresses
the game reads (an N64 SN GCC function). These objects are assembled here word by word, so no compiler is needed."""
import os
import sys

import pytest

from decompnet.rom import match
from decompnet.rom.desktop_judge import RustJudge
from decompnet.rom.symbols import Symbol, SymbolTable
from tests.test_rom_jump_table import (  # noqa: F401 (`judge` runs every case through both linkers)
    NAME,
    SHF_ALLOC,
    SHF_EXECINSTR,
    SHT_PROGBITS,
    SHT_REL,
    SHT_STRTAB,
    SHT_SYMTAB,
    STB_GLOBAL,
    STB_LOCAL,
    STRTAB,
    STT_FUNC,
    STT_OBJECT,
    STT_SECTION,
    SYMTAB,
    TEXT,
    _elf,
    _relocations,
    _symbols,
    _words,
    judge,
)

SHT_NOBITS, SHF_WRITE = 8, 1
DATA = 2  # the data section's index
FIRST, SECOND = 0x800CCE7C, 0x800CCE80
LOADS = (0x3C020000, 0x8C420000, 0x3C030000, 0x8C630000, 0x03E00008, 0)  # lui/lw twice, jr $ra
PAIRS = ((0, match.R_MIPS_HI16, 0), (4, match.R_MIPS_LO16, 0), (8, match.R_MIPS_HI16, 1), (12, match.R_MIPS_LO16, 1))


def _link(addresses, *, names=("first", "second"), section=".sbss", kind=SHT_NOBITS, flags=SHF_ALLOC | SHF_WRITE,
          symbols=()):
    """A function that loads two words of its own data section (offsets 0 and 4), against a game that loads them
    from `addresses`. `names`: the local objects at those offsets, or None to refer to the section itself."""
    mine = list(LOADS)
    if names is None:
        mine[3] |= 4  # the second load's addend into the section
        entries = [("", 0, 0, STB_LOCAL, STT_SECTION, DATA)]
        index = (1, 1)
    else:
        entries = [(name, 4 * i, 4, STB_LOCAL, STT_OBJECT, DATA) for i, name in enumerate(names)]
        index = (1, 2)
    code = _words(mine, ">")
    symtab, strtab = _symbols(">", [*entries, (NAME, 0, len(code), STB_GLOBAL, STT_FUNC, TEXT)])
    obj = _elf(">", [
        (".text", SHT_PROGBITS, SHF_ALLOC | SHF_EXECINSTR, 0, code, 0, 0),
        (section, kind, flags, 0, bytes(8), 0, 0),
        (".symtab", SHT_SYMTAB, 0, 0, symtab, STRTAB, len(entries) + 1),
        (".strtab", SHT_STRTAB, 0, 0, strtab, 0, 0),
        (".rel.text", SHT_REL, 0, 0, _relocations(">", [(at, rtype, index[n]) for at, rtype, n in PAIRS]), SYMTAB,
         TEXT),
    ])
    words = list(LOADS)
    for at, rtype, n in PAIRS:
        words[at // 4] = match._patch(words[at // 4], rtype, addresses[n], 0)
    target = match.RomTarget(NAME, 0x80001000, _words(words, ">"),
                             [(at, rtype, addresses[n]) for at, rtype, n in PAIRS], big_endian=True)
    table = SymbolTable()
    for name, address in symbols:
        table.add(Symbol(name, address, 4, "data"))
    return match.link(obj, NAME, target, table, lambda addr, size: bytes(size))


def _refused(result):
    assert not result.exact and any("no one address for .sbss" in p for p in result.problems), result.problems


def test_statics_laid_out_like_the_game_match():
    symbols = (("D_800CCE7C", FIRST), ("D_800CCE80", SECOND))
    result = _link((FIRST, SECOND), names=("D_800CCE7C", "D_800CCE80"), symbols=symbols)
    assert result.exact, result.problems


def test_statics_named_after_globals_in_another_order_are_refused():
    """Each name resolves to the address the game reads, but the object keeps them the other way round."""
    symbols = (("D_800CCE7C", FIRST), ("D_800CCE80", SECOND))
    result = _link((SECOND, FIRST), names=("D_800CCE80", "D_800CCE7C"), symbols=symbols)
    _refused(result)
    assert result.instructions_exact  # only the layout is wrong: that alone must keep it from matching


@pytest.mark.parametrize("names", [("first", "second"), None])
def test_unnamed_data_has_one_base_too(names):
    assert _link((FIRST, SECOND), names=names).exact
    assert not _link((SECOND, FIRST), names=names).exact  # the diff then shows one base: rows differ
    assert not _link((FIRST, FIRST + 0x18), names=names).exact


@pytest.mark.parametrize("section", [".rodata", ".rdata", ".lit8"])
def test_constants_are_placed_one_by_one(section):
    """The original file keeps other functions' constants between this one's, so no one base need exist."""
    result = _link((SECOND, FIRST), section=section, kind=SHT_PROGBITS, flags=SHF_ALLOC)
    assert result.exact, result.problems


def test_a_gateway_from_before_the_layout_rule_does_not_judge(tmp_path):
    """A source install without its own build runs the published gateway, which can be older than this rule."""
    if os.name == "nt":
        pytest.skip("the stand-in gateway is a script")
    stale = tmp_path / "gateway"
    stale.write_text(f"#!{sys.executable}\nimport sys\nfor line in sys.stdin:\n    print('{{\"result\": 4}}', flush=True)\n")
    stale.chmod(0o755)
    old = RustJudge(stale)
    try:
        assert old._exchange("ping", {}) is None
        assert not old.available
    finally:
        old.close()
