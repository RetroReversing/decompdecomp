"""A module linked without its KSEG0 bit (an N64 game's overlays address their switch tables at 0x00202810 while their
code runs at 0x8024xxxx): the judge reads the table through the code's own ROM delta and compares it byte for byte,
setting the bit only on entries that are the candidate's own code pointers."""

import struct

import pytest
import yaml

from decompnet.app import switch_tables
from decompnet.app.engine import RomNetwork
from decompnet.rom import split
from decompnet.rom.link import DataMismatch, LinkResult
from decompnet.rom.match import unrelocated_pointers

DISPATCH = [0x3C020000, 0x24422000, 0x00041880, 0x00621821, 0x8C620000, 0x00400008, 0x00000000, 0x03E00008,
            0x00000000, 0x03E00008, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000, 0x00000000]


def _game(entries=(0x101C, 0x1024)):
    rom = bytearray(0x3000)
    rom[0x1000:0x1040] = struct.pack(">16I", *DISPATCH)  # lui/addiu table 0x2000, addu, lw 0, jr
    rom[0x2000:0x2000 + 4 * len(entries)] = struct.pack(f">{len(entries)}I", *entries)
    cfg = {"segments": [{"name": "module", "type": "code", "start": 0x1000, "vram": 0x80001000},
                        {"type": "bin", "start": 0x1040}, [0x3000]]}
    return bytes(rom), cfg


def test_a_module_whose_switches_prove_it_maps_its_low_addresses():
    rom, cfg = _game()
    assert split.slot_data(cfg, rom) == [(0x1000, 0x1040, 0, 0, 0x3000)]


def test_no_mapping_without_proof():
    rom, cfg = _game(entries=(0x5000, 0x1024))  # an entry that doesn't jump into the module
    assert split.slot_data(cfg, rom) == []
    rom, cfg = _game(entries=(0x8000101C, 0x80001024))  # already relocated: nothing to undo
    assert split.slot_data(cfg, rom) == []


def test_only_the_candidates_code_pointers_are_relocated():
    stored = struct.pack(">3I", 0x0000101C, 0x00001024, 0x00000007)
    mine = struct.pack(">3I", 0x8000101C, 0x80001024, 0x00000007)
    assert unrelocated_pointers(stored, mine, {0, 4}, "big") == mine
    # a wrong entry stays wrong, and a word that isn't a code pointer is compared as stored
    wrong = struct.pack(">3I", 0x80001024, 0x8000101C, 0x80000007)
    assert unrelocated_pointers(stored, wrong, {0, 4}, "big") == stored
    assert unrelocated_pointers(stored, mine, {0}, "big")[4:8] == stored[4:8]


def test_a_module_linked_above_its_rom_offset_maps_from_its_first_byte():
    """A module linked at 0x00101000 whose code sits at ROM 0x1000 (its .rodata before the code, at ROM 0x2000 for
    0x00102000): link address 0 lies before the ROM, so the mapping starts at the ROM's first byte (an N64 game's
    script interpreter judged "the ROM has no bytes at D_00102058" with every instruction exact)."""
    rom = bytearray(0x3000)
    dispatch = [0x3C020010, *DISPATCH[1:]]  # lui 0x10: the table at 0x00102000
    rom[0x1000:0x1040] = struct.pack(">16I", *dispatch)
    rom[0x2000:0x2008] = struct.pack(">2I", 0x0010101C, 0x00101024)
    cfg = {"segments": [{"name": "module", "type": "code", "start": 0x1000, "vram": 0x80101000},
                        {"type": "bin", "start": 0x1040}, [0x3000]]}
    assert split.slot_data(cfg, bytes(rom)) == [(0x1000, 0x1040, 0, 0x100000, 0x103000)]
    # the same module whose table would sit before the ROM's first byte proves nothing
    rom[0x1000:0x1004] = struct.pack(">I", 0x3C020000)
    assert split.slot_data(cfg, bytes(rom)) == []


# addiu $v1,$a0,-1; sltiu $v0,$v1,3; beqz $v0; lui/addiu table 0x2000; sll; addu; lw; jr; nop; two arms; the end
SWITCH = [0x2483FFFF, 0x2C620003, 0x1040000A, 0x3C020000, 0x24422000, 0x00031880, 0x00621821, 0x8C620000, 0x00400008,
          0x00000000, 0x24050001, 0x24050002, 0x24050003, 0x03E00008, 0x00000000, 0x00000000]
ONE, TWO = 0x80001028, 0x8000102C


@pytest.fixture
def module(tmp_path):
    """Code linked at 0x00001000, run at 0x80001000 and stored at ROM 0x5000: its table is link address 0x2000."""
    rom_offset, vram, table = 0x5000, 0x80001000, 0x2000
    rom = bytearray(0x8000)
    code = struct.pack(">16I", *SWITCH)
    rom[rom_offset:rom_offset + len(code)] = code
    stored = struct.pack(">3I", 0x1028, 0x102C, 0x1028)
    # where the table's bytes are: the code's own ROM offset, moved as far as the relocated table is from the code
    at = rom_offset + (0x80000000 | table) - vram
    assert at == 0x6000
    rom[at:at + 12] = stored
    rows = {"segments": [{"name": "module", "type": "code", "start": rom_offset, "vram": vram},
                         {"type": "bin", "start": rom_offset + len(code)}, [len(rom)]]}
    (tmp_path / "rom.z64").write_bytes(rom)
    (tmp_path / "game.yaml").write_text(yaml.safe_dump(rows))

    class Engine:
        _roms: dict = {}
        config = {"platform": "n64", "rom": {"file": "rom.z64", "sha1": None},
                  "segments": [vars(s) for s in split.segments_from_config_data(rows)]}

        def cfg(self, proj):
            return self.config

        def is_rom(self, proj):
            return True

        def _rom(self, proj):
            return RomNetwork._rom(self, proj)

        def reader(self, proj, function=None):
            return RomNetwork.reader(self, proj, function)

        def symbols(self, pid):
            return type("Symbols", (), {"resolve": staticmethod(lambda name: table)})

    engine = Engine()
    engine._roms = {}
    proj = {"id": 1, "root": str(tmp_path), "config": "{}", "arch": "mips", "big_endian": True}
    fn = {"name": "f", "target": code, "vram": vram, "size": len(code), "rom_offset": rom_offset, "asm": ""}
    return engine, proj, fn, table, stored


def _mismatch(table, stored, *candidate):
    return LinkResult(None, False, instructions_exact=True, data_mismatches=[
        DataMismatch(table, stored, struct.pack(">3I", *candidate), frozenset({0, 4, 8}))])


def test_the_case_report_reads_a_module_table_as_the_game_loads_it(module):
    """Every switch of such a module stuck at score 1 (case labels alone wrong) had no case rows: the report compared
    the stored 0x00001028 with the loaded 0x80001028 and gave up."""
    net, proj, fn, table, stored = module
    assert net.reader(proj, fn)(table, 12) == stored  # as stored: the judge's own reading is untouched
    assert switch_tables.tables(net, proj, fn) == [(table, 1, [ONE, TWO, ONE])]
    rows = switch_tables.differences(net, proj, fn, _mismatch(table, stored, ONE, ONE, TWO))
    assert rows == [{"table": table, "case": 2, "target": TWO, "candidate": ONE},
                    {"table": table, "case": 3, "target": ONE, "candidate": TWO}]


def test_the_case_report_refuses_bytes_that_are_not_the_table(module):
    net, proj, fn, table, _ = module
    other = struct.pack(">3I", 0x102C, 0x1028, 0x1028)
    assert switch_tables.differences(net, proj, fn, _mismatch(table, other, ONE, ONE, TWO)) == []


def test_only_a_table_below_kseg0_of_code_above_it_gets_the_bit():
    assert switch_tables._loaded(0x2000, 0x80001000, [0x1028]) == [ONE]
    assert switch_tables._loaded(0x80002000, 0x80001000, [0x1028]) == [0x1028]
    assert switch_tables._loaded(0x2000, 0x1000, [0x1028]) == [0x1028]


def test_a_table_read_through_the_assembly_gets_the_bit_too(module):
    """A dispatch the binary reader can't follow is read from the assembly's `%hi(jtbl_...)`."""
    net, proj, fn, table, _ = module
    asm = "addiu $v1, $a0, -1\nsltiu $v0, $v1, 3\nbeqz $v0, .L\nlui $v0, %hi(jtbl_2000)\n"
    assert switch_tables.read(net, proj, dict(fn, target=bytes(64), asm=asm)) == [(1, [ONE, TWO, ONE])]
