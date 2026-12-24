"""The GBA's behaviour check and call hints (consoles/gba/behaviour.py, arch/arm_call_hints.py): the reader and the
comparison with no tool; and, where the tools are installed (CI has none), the homemade game (projects/demo-gba-play)
recorded in the reference emulator and replayed both ways."""
from __future__ import annotations

import shutil

import pytest
from elftools.elf.elffile import ELFFile

from decompnet import toolchains
from decompnet.app import behaviour, call_hints
from decompnet.app.tools import _supports
from decompnet.arch import arm_call_hints
from decompnet.consoles import get as console_of
from decompnet.consoles.gba import behaviour as gba
from decompnet.consoles.gba import emulator, matched

from .test_gba_matched import INPUT, change_c, demo  # noqa: F401 - the demo game's fixture

quiet = lambda *a: None  # noqa: E731
needs_tools = pytest.mark.skipif(
    any(toolchains.installed(t) is None for t in (*matched.TOOLS, "gba-core", "mgba"))
    or not (shutil.which("cc") or shutil.which("xcrun")), reason="needs the matched build's tools and mGBA")


class Calls:
    """A recording for the reader, with no file."""

    def __init__(self, code, gpr, memory=None, thumb=True):
        self.code, self.gpr, self.pc, self.thumb, self.memory = bytes.fromhex(code), gpr, 0x08000000, thumb, memory or {}

    def read(self, address, width=4):
        return self.memory.get(address)


# push {r4, lr}; adds r4, r0, #0; lsls r1, r1, #0x18; lsrs r1, r1, #0x18; ldrh r2, [r4, #6]; str r1, [r4, #8]; pop {r4, pc}
THUMB = "10b5041c0906090ee288a16010bd"


def test_the_reader_finds_the_arguments_the_narrow_ones_and_the_fields():
    calls = [Calls(THUMB, [0x02000100, n, 7, 9] + [0] * 11, {0x02000106: 40 + n}) for n in (1, 200)]
    hints = arm_call_hints.summarize("", calls)
    assert hints["count"] == 2 and hints["narrow"] == {1: "u8"}
    assert [(i["arg"], i["kind"]) for i in hints["ints"]] == [(0, "pointer"), (1, "integer")]
    assert [(f["arg"], f["offset"], f["width"], f["kinds"]) for f in hints["fields"]] == [(0, 6, 2, ["load"]),
                                                                                         (0, 8, 4, ["store"])]
    assert (hints["fields"][0]["min"], hints["fields"][0]["max"]) == (41, 240)
    text = " ".join(arm_call_hints.lines(hints))
    assert "r0 a pointer into memory in all 2 calls" in text and "r1 1..200 (fits u8" in text and "r0+0x6 16-bit 41..240" in text
    # ARM code: and r0, r0, #0xff ; bx lr
    assert arm_call_hints.summarize("", [Calls("ff0000e21eff2fe1", [5] * 15, thumb=False)])["narrow"] == {0: "u8"}


def test_nothing_recorded_or_read_says_nothing():
    assert arm_call_hints.lines(arm_call_hints.summarize("", [])) == []
    # movs r0, #1; bx lr: it reads no argument
    hints = arm_call_hints.summarize("", [Calls("012070 47".replace(" ", ""), [0] * 15)])
    assert hints["count"] == 0 and arm_call_hints.lines(hints) == []


def test_the_gba_has_the_checks_and_tools_but_no_candidate_comparison():
    console = console_of("gba")
    assert {"behaviour", "call_hints"} <= console.emulator_checks and console.behaviour is gba
    assert _supports(console, "compare_behaviour", False) and _supports(console, "get_call_hints", False)
    assert not _supports(console, "compare_candidate_behaviour", False)


def dump(words: dict[int, int]) -> bytes:
    out = bytearray(emulator.DUMP_SIZE if hasattr(emulator, "DUMP_SIZE") else sum(s for _, s, _ in emulator.REGIONS))
    for address, value in words.items():
        offset = next(o + address - b for b, s, o in emulator.REGIONS if b <= address < b + s)
        out[offset:offset + 4] = value.to_bytes(4, "little")
    return bytes(out)


class Rec:
    def read(self, address, width=4):
        return None


def test_results_and_memory_are_compared_but_not_the_dead_stack_or_the_clock():
    sp = 0x03007E00
    before = dump({0x02000010: 5})
    rom = {"r0": 0x10, "r1": 1, "low": sp - 0x40, "memory": dump({0x02000010: 7, sp - 0x20: 1, 0x04000006: 3})}
    c = {"r0": 0x110, "r1": 2, "low": sp, "memory": dump({0x02000010: 7, sp - 0x20: 9, 0x04000006: 100})}
    compare = lambda **kw: gba.compare_results(Rec(), before, rom, {**c, **kw}, sp, 1, hex)  # noqa: E731
    assert compare() == [], "a u8's result is its low byte; the callee's frames and VCOUNT aren't its effects"
    assert compare(r0=0x11) == ["r0: the ROM's code 00000010, your C 00000011"]
    assert gba.compare_results(Rec(), before, rom, c, sp, 0, hex) == [], "a void function's r0 isn't a result"
    assert gba.compare_results(Rec(), before, rom, c, sp, 8, hex) == [
        "r0: the ROM's code 00000010, your C 00000110", "r1: the ROM's code 00000001, your C 00000002"]
    assert compare(memory=dump({0x02000010: 8})) == [
        "memory at 0x2000010 (1 words): the ROM's code 00000007, your C 00000008, before the call 00000005"]
    above = compare(memory=dump({0x02000010: 7, sp: 1}))
    assert above and above[0].startswith(f"memory at {hex(sp)}"), "the caller's stack is compared"
    assert gba.result_width("void", False) == 0 and gba.result_width("void", True) == 4
    assert gba.result_width("i16", False) == 2 and gba.result_width("i64", False) == 8 and gba.result_width("ptr", False) == 4


# ---- the homemade game ----


@pytest.fixture
def game(demo, monkeypatch):  # noqa: F811
    """The demo project as an import leaves it: each function's bytes in its row, and names for addresses."""
    net, root, rows, _, _ = demo
    monkeypatch.setenv("DECOMP_EMULATOR", "1")
    image = (root / "rom.gba").read_bytes()
    with net.store.tx() as db:
        for r in rows:
            at = r.get("rom", r["vram"] - 0x08000000)
            db.execute("UPDATE functions SET target=?, asm=? WHERE name=?", (image[at:at + r["size"]], r["name"], r["name"]))
    table = net.symbols(1)
    table.label = lambda address: f"0x{address:08X}"
    return net, root


@needs_tools
def test_matching_c_agrees_on_every_replayed_call_and_a_wrong_constant_is_shown(game):
    net, root = game
    said = behaviour.compare(net, "game", "move_ball", calls=3, vis=300, input=INPUT)
    assert "3 of 3 calls behave the same." in said, said
    result = behaviour.batch(net, "game", vis=600, input=INPUT, log=quiet)
    print(result)
    assert result["differs"] == 0 and result["errors"] == 0 and result["same"] > 20 and result["unit"] == "frames"
    change_c(net, "move_ball", "speed.y += 1;", "speed.y += 2;")  # one constant, wrong
    try:
        said = behaviour.compare(net, "game", "move_ball", calls=3, vis=300, input=INPUT)
        print(said)
        assert "differs" in said and "memory at" in said, said
        result = behaviour.batch(net, "game", vis=600, input=INPUT, log=quiet)
        assert result["functions_differing"] == ["move_ball"], result
    finally:
        change_c(net, "move_ball", "speed.y += 2;", "speed.y += 1;")


@needs_tools
def test_hints_come_from_the_recorded_calls(game):
    net, _ = game
    proj = net.project_row("game")
    with net.progress.view():
        fn = net.project_store(proj["id"]).one("SELECT * FROM functions WHERE project_id=? AND name='move_ball'", proj["id"])
    assert call_hints.brief_lines(net, proj, fn) == [] or call_hints.saved(net, proj, fn)
    said = call_hints.record(net, "game", "move_ball", calls=4, vis=300, input=INPUT)
    print(said)
    assert "r0 a pointer into memory" in said
    assert any("Recorded calls" in line for line in call_hints.brief_lines(net, proj, fn))


# ---- Make calls agree ----


@needs_tools
def test_make_calls_agree_rewrites_a_disagreement_and_every_function_still_matches(game):
    """draw_score's definition takes a word it never reads, which main doesn't pass: the disagreement is put right, and
    what is kept is judged byte for byte."""
    import json

    from decompnet import toolchains as tools
    from decompnet.app import matched_play
    from decompnet.port import call_fixes
    from decompnet.rom.symbols import Symbol, SymbolTable

    net, root = game
    builder = root.parent / "demo" / "demobounce.elf"
    with open(builder, "rb") as f:
        symbols = [Symbol(s.name, s["st_value"] & ~1, "func" if s["st_info"]["type"] == "STT_FUNC" else "data", s["st_size"])
                   for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols() if s.name and not s.name.startswith("$")]
    # (the judge wants real names for addresses and the flags the game was built with; the fixture's stand-ins go back after)
    stood_in, table = net.symbols, SymbolTable(symbols)
    net.symbols = lambda pid: table
    with net.store.tx() as db:
        config = db.execute("SELECT config FROM projects WHERE slug='game'").fetchone()[0]
        header = db.execute("SELECT header FROM context_versions").fetchone()[0]
        sources = dict(db.execute("SELECT name, matched_source FROM functions WHERE name IN ('main','draw_score')"))
        changed = {**json.loads(config), "compiler": {"toolchain": "agbcc", "flags": list(tools.get("agbcc").flags)}}
        db.execute("UPDATE projects SET config=? WHERE slug='game'", (json.dumps(changed),))
        db.execute("UPDATE context_versions SET header=?",
                   (header.replace("void draw_score(void);", ""),))
    change_c(net, "draw_score", "void draw_score(void)", "void draw_score(s32 unused)")
    change_c(net, "main", "int main(void) {", "void draw_score(void);\nint main(void) {")
    try:
        proj = net.project_row("game")
        judged = lambda: net.regression_test(proj, net._context(proj["id"])["header"])  # noqa: E731
        before = judged()  # (the fixture's stand-in for code never loaded there never matched)
        assert [name for name, _ in before] == ["never_loaded"], before
        matched_play.build(net, "game", quiet)
        calls = json.loads((matched.folder(root) / "calls.json").read_text())
        assert ("draw_score", "missing-arguments") in {(r["callee"], r["kind"]) for r in calls["main"]}
        result = call_fixes.fix(net, "game", quiet)
        print(result)
        assert result["after_calls"] < result["before_calls"] and result["rebuilt"] and not result["behind_port"]
        assert judged() == before, "every kept rewrite still matches"
        with net.store.tx() as db:
            after = dict(db.execute("SELECT name, matched_source FROM functions WHERE name IN ('main','draw_score')"))
        assert "PORT" not in after["main"] + after["draw_score"]
        assert "draw_score(void)" in after["draw_score"]
    finally:
        net.symbols = stood_in
        with net.store.tx() as db:
            db.execute("UPDATE projects SET config=? WHERE slug='game'", (config,))
            db.execute("UPDATE context_versions SET header=?", (header,))
            for name, source in sources.items():
                db.execute("UPDATE functions SET matched_source=?, best_source=NULL WHERE name=?", (source, name))
