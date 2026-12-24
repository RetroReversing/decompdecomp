"""search_rom: an instruction sequence or a byte pattern searched through the original game, read-only."""
import sqlite3

import pytest

from decompnet import consoles
from decompnet.agents.api import api_tool_schemas
from decompnet.app import rom_search, tool_policy, tools
from decompnet.network import NetworkError
from decompnet.rom.split import Segment

A = """glabel func_80001000
/* 1000 80001000 3C028004 */  lui         $v0, %hi(D_80045478)
/* 1004 80001004 24425478 */  addiu       $v0, $v0, 0x5478
/* 1008 80001008 03E00008 */  jr          $ra
/* 100C 8000100C 00000000 */   nop
"""
B = """glabel func_80001010
/* 1010 80001010 27BDFFE8 */  addiu       $sp, $sp, -0x18
/* 1014 80001014 3C038004 */  lui         $v1, %hi(D_80045478)
/* 1018 80001018 8C625478 */  lw          $v0, 0x5478($v1)
/* 101C 8000101C 03E00008 */  jr          $ra
/* 1020 80001020 27BD0018 */   addiu       $sp, $sp, 0x18
"""


G = """\tthumb_func_start sub_08000100
sub_08000100: @ 08000100
\tpush {r4, lr}
\tldr r0, _08000110 @ =0x03001234
\tbl sub_08000200
\tb _08000114
\t.byte 0x00, 0x00
\t.2byte 0xFFFF
_08000110: .4byte 0x03001234
_08000114:
\t.inst 0x1C1B
\tpop {r4}
"""


def rows_of(name, vram, size, asm, meta="{}"):
    return [(name, vram, vram & 0xFFFFFF, size, "open", asm, meta)]


class Store:
    def __init__(self, rows=(("func_80001000", 0x80001000, 0x1000, 16, "open", A, "{}"),
                             ("func_80001010", 0x80001010, 0x1010, 20, "matched", B, "{}"))):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.execute("CREATE TABLE functions(id INTEGER PRIMARY KEY, project_id INT, name TEXT, vram INT, "
                        "rom_offset INT, size INT, status TEXT, asm TEXT, meta TEXT)")
        for i, row in enumerate(rows, 1):
            self.db.execute("INSERT INTO functions VALUES(?,?,?,?,?,?,?,?,?)", (i, 1, *row))

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()


class Net:
    def __init__(self, platform="n64", rows=None):
        self.store = Store(rows) if rows else Store()
        self.platform = platform
        rom = bytearray(0x2000)
        rom[0x1000:0x1008] = bytes.fromhex("3C0280042442")[:6] + b"\x54\x78"
        rom[0x1500:0x1504] = bytes.fromhex("3C028004")  # a word outside every function
        self.rom = bytes(rom)

    def _project(self, slug):
        return {"id": 1, "slug": slug}

    def console(self, proj):
        return consoles.get(self.platform)

    def project_store(self, project_id):
        return self.store

    def _rom(self, proj):
        return self.rom, [Segment("main", 0x1000, 0x1400, 0x80001000), Segment("ovl", 0x1400, 0x1800, 0x80090000, "ovl")]


def test_registered_for_rom_projects_only():
    assert 'search_rom' in tools.HANDLERS and 'search_rom' in tools.READ_ONLY and 'search_rom' in tools.QUICK_TOOLS
    assert 'search_rom' in tools.tool_names(False) and 'search_rom' not in tools.tool_names(True)
    assert 'search_rom' in tool_policy.PRESETS['investigation'][1]
    assert 'search_rom' in {t['function']['name'] for t in api_tool_schemas()}


def test_instruction_sequences_match_consecutive_instructions_across_functions():
    text = rom_search.run(Net(), None, "g", r"lui .*, %hi\(D_80045478\); (addiu|lw) ")
    assert text.startswith("2 place(s) in 2 function(s)")
    assert "func_80001000 at 0x80001000 (open)" in text
    assert "func_80001010 at 0x80001014 (matched)" in text and "8C625478" not in text and "lw          $v0" not in text
    assert "lw $v0, 0x5478($v1)" in text


def test_a_step_that_is_not_the_next_instruction_does_not_match():
    assert "0 place(s)" in rom_search.run(Net(), None, "g", "lui .*; jr ")
    assert "0 place(s)" in rom_search.run(Net(), None, "g", "addiu .*; lui .*", status="open")


def test_status_limits_the_functions_searched_and_limit_the_hits():
    assert rom_search.run(Net(), None, "g", "jr ", status="matched").startswith("1 place(s) in 1 function(s)")
    capped = rom_search.run(Net(), None, "g", "jr ", limit=1)
    assert capped.startswith("1+ place(s)") and "narrow the pattern" in capped


def test_bytes_are_found_in_data_too_and_say_where_they_load():
    text = rom_search.run(Net(), None, "g", "3C02???? 2442????", kind="bytes")
    assert text.startswith("1 place(s) in the ROM")
    assert "ROM 0x1000, loads at 0x80001000, inside func_80001000" in text
    text = rom_search.run(Net(), None, "g", "3C028004", kind="bytes")
    assert "ROM 0x1500, loads at 0x80090100 (overlay ovl)" in text and "inside" not in text.split("ROM 0x1500")[1]
    assert "ROM 0x1000" in text


def test_whole_words_are_found_only_at_word_boundaries():
    net = Net()
    net.rom = b"\x00" * 0x1001 + bytes.fromhex("3C028004") + b"\x00" * 0xFFB
    assert "0 place(s)" in rom_search.run(net, None, "g", "3C028004", kind="bytes")
    assert "1 place(s)" in rom_search.run(net, None, "g", "3C 02 80 04", kind="bytes")


def test_a_nibble_wildcard_and_bad_input():
    regex, length, words = rom_search.parse_bytes("0x3C?2 ?0")
    assert length == 3 and not words and regex.fullmatch(bytes.fromhex("3C0270")) and not regex.fullmatch(bytes.fromhex("3C0271"))
    for bad in ("", "3C0", "ZZ", "????", "00" * 65):
        with pytest.raises(NetworkError):
            rom_search.parse_bytes(bad)
    for bad in ("", " ; ", "a(", ";".join(["x"] * 13), "x" * 401):
        with pytest.raises(NetworkError):
            rom_search.parse_instructions(bad)
    with pytest.raises(NetworkError, match="kind"):
        rom_search.run(Net(), None, "g", "x", kind="text")


def test_a_gba_listing_is_searched_though_it_writes_no_addresses():
    """Every search of a GBA game answered "0 place(s)": only splat's `/* rom address word */` lines were read."""
    net = Net("gba", rows_of("sub_08000100", 0x08000100, 0x18, G, '{"thumb": true}'))
    text = rom_search.run(net, None, "g", "push .*lr; ldr .*=0x03001234; bl ; b ")
    assert text.startswith("1 place(s) in 1 function(s)") and "sub_08000100 at 0x08000100 (open)" in text
    assert "08000104: bl sub_08000200" in text and "08000108: b _08000114" in text  # (a Thumb bl is 4 bytes)
    text = rom_search.run(net, None, "g", r"\.inst; pop")  # the literal pool and the padding aren't instructions
    assert "08000114: .inst 0x1C1B" in text and "08000116: pop {r4}" in text
    assert "0 place(s)" in rom_search.run(net, None, "g", r"\.4byte|\.byte|func_start")


def test_an_arm_function_of_a_gba_game_counts_four_bytes_an_instruction():
    asm = "\tarm_func_start sub_08000100\nsub_08000100: @ 08000100\n\tmov r0, #1\n\tbx lr\n"
    text = rom_search.run(Net("gba", rows_of("sub_08000100", 0x08000100, 8, asm)), None, "g", "bx lr")
    assert "at 0x08000104" in text


def test_a_ps3_listing_is_searched():
    from decompnet.consoles.ps3.split import render_asm

    asm = render_asm("func_00010000", 0x10000, bytes.fromhex("386000014E800020"), [])
    text = rom_search.run(Net("ps3", rows_of("func_00010000", 0x10000, 8, asm)), None, "g", "li r3, 1; blr")
    assert text.startswith("1 place(s) in 1 function(s)") and "00010004: blr" in text


def test_what_is_past_a_shortened_functions_end_is_not_its_code():
    net = Net("n64", rows_of("func_80001000", 0x80001000, 8, A))
    assert "0 place(s) in 1 function(s)" in rom_search.run(net, None, "g", "jr ")


def test_a_project_the_search_cannot_read_never_answers_no_places():
    unreadable = rows_of("sub_08000100", 0x08000100, 4, "\tthumb_func_start sub_08000100\n@ found by an agent\n")
    with pytest.raises(NetworkError, match="could not search: none of the 1 function"):
        rom_search.run(Net("gba", unreadable), None, "g", "mov")
    some = Net("gba", unreadable + rows_of("sub_08000100", 0x08000100, 0x18, G))
    for pattern in ("push", "swi"):  # found or not, what was left out is said
        assert "1 more function(s) could not be searched" in rom_search.run(some, None, "g", pattern)


def test_whole_words_are_found_at_thumb_boundaries_in_a_gba_game():
    net = Net("gba")
    net.rom = b"\0" * 0x1002 + bytes.fromhex("F0B5041C") + b"\0" * 0x100
    assert "ROM 0x1002" in rom_search.run(net, None, "g", "F0B5041C", kind="bytes")
    net.rom = net.rom[1:]
    assert "0 place(s)" in rom_search.run(net, None, "g", "F0B5041C", kind="bytes")


def test_no_bytes_found_says_where_it_looked():
    net = Net("ps")
    net.rom = b"\0" * 0x1002 + bytes.fromhex("3C028004") + b"\0" * 0x100
    text = rom_search.run(net, None, "g", "3C028004", kind="bytes")
    assert "0 place(s)" in text and "multiple of 4 bytes" in text and "ROM 0x1002" in text and "little-endian" in text
    assert "little-endian" not in rom_search.run(Net(), None, "g", "12345678", kind="bytes")
