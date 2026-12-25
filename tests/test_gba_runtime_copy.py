"""A second runtime copy of a GBA function holds the first copy's addresses (its switch's jump table)."""
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from elftools.elf.elffile import ELFFile

from decompnet import toolchains
from decompnet.arch import arm
from decompnet.consoles.gba import export as gba_export
from decompnet.rom.symbols import Symbol, SymbolTable

BASE = 0x08000000
FIRST, SECOND = BASE + 0x100, BASE + 0x200
pytestmark = pytest.mark.skipif(toolchains.installed("arm-gnu") is None, reason="needs arm-gnu")

# a table of pointers into the function itself, in its code and (`apart`) in a section of its own
INSIDE = "    nop\n    bx lr\n    .align 2\n    .word .Lcase\n"
APART = "    ldr r0, .Lpool\n    bx lr\n    .align 2\n.Lpool:\n    .word .Ltable\n"
TABLE = "    .section .rodata\n    .align 2\n.Ltable:\n    .word .Lcase\n"


def _object(tmp_path, body: str, after: str = "") -> bytes:
    (tmp_path / "f.s").write_text(".syntax unified\n.text\n.thumb\n.thumb_func\n.global f\n.type f, %function\nf:\n"
                                  "    nop\n.Lcase:\n" + body + ".size f, .-f\n" + after)
    gnu = toolchains.require("arm-gnu") / "bin"
    subprocess.run([str(gnu / "arm-none-eabi-as"), "-mcpu=arm7tdmi", "-o", "f.o", "f.s"], cwd=tmp_path, check=True)
    return (tmp_path / "f.o").read_bytes()


def _word(value: int) -> bytes:
    return value.to_bytes(4, "little")


def _rom(pieces: dict[int, bytes]):
    image = bytearray(0x400)
    for at, data in pieces.items():
        image[at - BASE:at - BASE + len(data)] = data
    return lambda addr, n: bytes(image[addr - BASE:addr - BASE + n]) if BASE <= addr <= BASE + 0x400 - n else None


def _link(obj, at, code, rom):
    table = SymbolTable([Symbol(f"sub_{a:08X}", a, len(code), "func") for a in (FIRST, SECOND)])
    return arm.link(obj, "f", arm.ArmTarget("f", at, code, thumb=True), table, rom)


def test_a_copys_jump_table_may_hold_the_first_copys_addresses(tmp_path):
    obj = _object(tmp_path, INSIDE)
    head = bytes.fromhex("c046c0467047c046")  # nop; nop; bx lr; padding
    first = head + _word(FIRST + 2)
    for at in (FIRST, SECOND):
        result = _link(obj, at, first, _rom({FIRST: first, at: first}))
        assert result.exact, result.problems
    # not a copy: the function at that address is other code, or the word points at another place in it
    other = bytes.fromhex("0020c0467047c046") + first[8:]
    assert not _link(obj, SECOND, first, _rom({FIRST: other, SECOND: first})).exact
    wrong = head + _word(FIRST + 4)
    assert not _link(obj, SECOND, wrong, _rom({FIRST: wrong, SECOND: wrong})).exact


def test_a_table_in_a_section_of_its_own_may_too(tmp_path):
    obj = _object(tmp_path, APART, TABLE)
    where = BASE + 0x300
    code = bytes.fromhex("c04601487047c046") + _word(where)  # nop; ldr r0, [pc]; bx lr
    for held, matches in ((FIRST + 2, True), (SECOND + 2, True), (FIRST + 4, False)):
        result = _link(obj, SECOND, code, _rom({FIRST: code, SECOND: code, where: _word(held)}))
        assert result.exact == matches, (hex(held), result.problems)
    assert not _link(obj, SECOND, code, _rom({SECOND: code, where: _word(FIRST + 2)})).exact


def test_the_export_writes_the_first_copys_addresses(tmp_path):
    _object(tmp_path, INSIDE)
    first = bytes.fromhex("c046c0467047c046") + _word(FIRST + 2)
    (tmp_path / "baserom.gba").write_bytes(_rom({FIRST: first, SECOND: first})(BASE, 0x400))
    (tmp_path / "build.json").write_text(json.dumps({"image": "baserom.gba", "base": BASE, "symbols": {},
                                                     "functions": []}))
    shutil.copyfile(Path(gba_export.__file__).with_name("export_build.py"), tmp_path / "build.py")
    spec = importlib.util.spec_from_file_location("gba_copy_build_under_test", tmp_path / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    gnu = toolchains.require("arm-gnu") / "bin"
    for at in (FIRST, SECOND):
        shutil.copyfile(tmp_path / "f.o", tmp_path / "g.o")
        build.keep_copied_pointers("g.o", {"name": "f", "addr": at, "size": len(first), "thumb": True})
        subprocess.run([str(gnu / "arm-none-eabi-ld"), f"-Ttext=0x{at:08X}", "-e", "0", "-o", "g.elf", "g.o"],
                       cwd=tmp_path, check=True)
        subprocess.run([str(gnu / "arm-none-eabi-objcopy"), "-O", "binary", "-j", ".text", "g.elf", "g.bin"],
                       cwd=tmp_path, check=True)
        assert (tmp_path / "g.bin").read_bytes()[:len(first)] == first
        # objdiff refuses an object with an empty relocation, and the whole progress report with it
        with open(tmp_path / "g.o", "rb") as f:
            rels = ELFFile(f).get_section_by_name(".rel.text")
            assert [r["r_info_type"] for r in rels.iter_relocations()] == ([2] if at == FIRST else [])
