"""Seeded variations of recorded calls (app/behaviour_variations.py): a branch the recorded call didn't take is compared,
the same way for the same seed, and a changed call the original can't finish says nothing. The two sides are stand-ins
written here (CI has no game, emulator or recompiler)."""
import hashlib
import json
import random
import struct
import types

import pytest

from decompnet import structs
from decompnet.app import behaviour
from decompnet.app import behaviour_variations as variations
from decompnet.app.engine import RomNetwork
from decompnet.consoles.gba import behaviour as gba
from decompnet.consoles.gba import emulator as mgba
from decompnet.consoles.n64 import behaviour as n64
from decompnet.consoles.n64 import emulator

PICK, THING, NEXT = 0x80000400, 0x80001000, 0x80001800
quiet = lambda *a: None  # noqa: E731
# s32 pick(Thing *t, s32 mode): 7, but 9 when t->state (+0x10) is 37
ASM = """glabel pick
    lh    $v1, 0x10($a0)
    lw    $t7, 0x14($a0)
    addiu $at, $zero, 0x25
    bne   $v1, $at, .L1
    sw    $a1, 0x18($a0)
    jr    $ra
    addiu $v0, $zero, 9
.L1:
    jr    $ra
    addiu $v0, $zero, 7
"""


def record(base, gpr=None, fpr=None, memory=None):
    registers, floats, ram = [0] * 34, [0] * 32, bytearray(0x4000)
    for n, value in (gpr or {}).items():
        registers[n] = value | (0xFFFFFFFF00000000 if value >> 31 else 0)
    for n, value in (fpr or {}).items():
        floats[n] = value
    for address, value in (memory or {}).items():
        ram[address - 0x80000000:address - 0x80000000 + 4] = value.to_bytes(4, "big")
    emulator.Path(f"{base}.state").write_text(
        " ".join([f"{PICK:08X}", *(f"{r:016X}" for r in registers), *(f"{f:08X}" for f in floats)]) + "\n")
    emulator.Path(f"{base}.rdram").write_bytes(ram)


@pytest.fixture
def game(tmp_path, monkeypatch):
    """A project with `pick` matched; its recorded call has state 5, so the state 37 branch isn't taken. `sides` holds what
    each side does with (registers, memory), returning $v0 (or a dict of what run_one says)."""
    net = RomNetwork(tmp_path / "app.db", tmp_path)
    image = bytes(0x2000)
    (tmp_path / "game.z64").write_bytes(image)
    cfg = dict(kind="rom", platform="n64", rom=dict(file="game.z64", sha1=hashlib.sha1(image).hexdigest()),
               segments=[dict(name="main", rom_start=0x1000, rom_end=0x2000, vram=0x80000400)],
               compiler={"toolchain": "gcc-2.7.2-kmc", "flags": []})
    with net.store.tx() as db:
        pid = db.execute("INSERT INTO projects(slug,name,arch,big_endian,root,config) VALUES(?,?,?,?,?,?)",
                         ("game", "game", "mips", 1, str(tmp_path), json.dumps(cfg))).lastrowid
        db.execute("INSERT INTO functions(project_id,name,size,n_insns,vram,status,asm,relocs,matched_source,meta) "
                   "VALUES(?,?,?,?,?,?,?,?,?,?)", (pid, "pick", 36, 9, PICK, "matched", ASM, "[]",
                                                 "s32 pick(Thing *t, s32 mode) {\n    return 0;\n}", "{}"))
    console = type(net.console(net.project_row("game")))

    def original(regs, ram):
        return 9 if ram[0x1010:0x1012] == b"\x00\x25" else 7
    sides = {"recompiled": original, "decompiled": lambda regs, ram: 7, "ran": []}

    class Emulator:
        read_recording = staticmethod(emulator.read_recording)

        def ensure(self, log=print):
            return None

        def run(self, rom, vis, *, breaks, record, on_record=None, **kw):
            base = emulator.Path(record[0]) / f"{PICK:08X}_0"
            globals()["record"](base, {4: THING, 5: 3, 29: 0x80003000}, memory={THING + 0x10: 5 << 16, THING + 0x14: NEXT})
            if on_record:
                on_record(base)
            return emulator.Run(vis=vis, recorded=[base])

    def side(which, state, rdram, out, timeout):
        regs, ram = n64._state(emulator.Path(state)), emulator.Path(rdram).read_bytes()
        sides["ran"].append((which, regs["gpr"][4:8], ram, timeout))
        result = sides[which](regs, ram)
        if isinstance(result, dict) and not result.get("ok", True):
            return result
        emulator.Path(f"{out}.rdram").write_bytes(ram)
        return {"ok": True, "v0": result, "v1": 0, "f0": 0, "f1": 0, "rdram": emulator.Path(f"{out}.rdram"),
                "runtime": sides.get("runtime", lambda ram: [])(ram)}

    class Recompiler:
        NAME, ABOUT, ETA, RUNTIME = "stand-in", "stand-in", "", None

        @staticmethod
        def load(root):
            return None

        @staticmethod
        def run_one(program, vram, state, rdram, out, timeout=60):
            return side("recompiled", state, rdram, out, timeout)

    monkeypatch.setattr(console, "emulator", Emulator())
    monkeypatch.setattr(console, "recompiler", Recompiler())
    monkeypatch.setattr(n64, "prepare", lambda net, slug, proj, console, *a: n64.Side(console, "h", "p", "r", set()))
    monkeypatch.setattr(n64, "_port_call", lambda program, rom, vram, state, rdram, out, timeout=60:
                        side("decompiled", state, rdram, out, timeout))
    yield net, tmp_path, sides
    if hasattr(net, "autosave"):
        net.autosave.close()


def test_a_branch_bug_the_recorded_call_misses_is_found_by_a_variation_and_again_by_its_seed(game):
    net, root, sides = game
    assert "differ" not in behaviour.compare(net, "game", "pick", vary=0), "the recorded call shows nothing"
    said = behaviour.compare(net, "game", "pick", vary=40, seed=3)
    assert "1 of 1 calls behave the same." in said, "a variation's difference isn't the recorded call's"
    assert "of call 1 (seed 3) differs, with " in said and "a0+0x10 (80001010) 5 -> 37" in said, said
    assert "$v0: recompiled 00000009, decompiled 00000007" in said and "the game may never pass them" in said
    assert behaviour.compare(net, "game", "pick", vary=40, seed=3) == said, "the same seed, the same answer"
    assert not list((root / "build").rglob("*.variation.*")), "the changed recordings aren't kept"
    pointers = {ram[0x1014:0x1018] for _, _, ram, _ in sides["ran"]}
    assert pointers == {NEXT.to_bytes(4, "big")} and {regs[0] & 0xFFFFFFFF for _, regs, _, _ in sides["ran"]} == {THING}


def test_check_behaviour_counts_a_variations_difference_apart(game):
    from decompnet.port.readiness import describe, readiness
    net, root, sides = game
    result = behaviour.batch(net, "game", vis=600, vary=40, seed=3, log=quiet)
    assert (result["same"], result["differs"], result["functions_differing"]) == (1, 0, [])
    [found] = result["variations"]["differing"]
    assert found["name"] == "pick" and found["seed"] == 3 and "a0+0x10 (80001010) 5 -> 37" in found["changed"]
    said = behaviour.compare(net, "game", "pick", vary=40, seed=3)
    assert f"variation {found['variation']} of call 1 (seed 3)" in said, "compare_behaviour gives the same variation"
    with net.progress.view():
        report = readiness(net, "game")
    assert "pick (seed 3, variation" in describe(report)
    assert not any("behave differently from the original" in b for b in report["blockers"])
    # C that has the branch: every variation agrees; other settings check it again, and none is asked for with 0
    sides["decompiled"] = sides["recompiled"]
    result = behaviour.batch(net, "game", vis=600, vary=20, seed=3, log=quiet)
    assert result["variations"]["ran"] == 20 and result["variations"]["differing"] == []
    assert behaviour.batch(net, "game", vis=600, vary=0, log=quiet)["variations"] is None


@pytest.mark.parametrize("bad", ["crash", "runtime"])
def test_a_variation_the_original_cannot_finish_says_nothing(game, bad):
    net, _, sides = game
    changed = lambda ram: ram[0x1010:0x1012] != b"\x00\x05"  # noqa: E731
    if bad == "crash":
        good = sides["recompiled"]
        sides["recompiled"] = lambda regs, ram: {"ok": False, "error": "stopped (-11)"} if changed(ram) else good(regs, ram)
    else:
        sides["runtime"] = lambda ram: ["osRecvMesg"] if changed(ram) else []
    sides["decompiled"] = lambda regs, ram: 1 if changed(ram) else 7  # would differ, if it were compared
    said = behaviour.compare(net, "game", "pick", vary=20)
    assert "can't be told" in said and "differs" not in said, said


def test_only_the_decompiled_side_not_returning_is_a_difference_and_a_recorded_calls_limits_stay(game):
    net, _, sides = game
    sides["decompiled"] = lambda regs, ram: 7 if ram[0x1010:0x1012] == b"\x00\x05" else {"ok": False, "error": "trap"}
    said = behaviour.compare(net, "game", "pick", vary=20)
    assert "the decompiled C didn't get back, the recompiled did: trap" in said
    assert {(which, limit) for which, _, _, limit in sides["ran"][:2]} == {("recompiled", 60), ("decompiled", 60)}
    assert {(which, limit) for which, _, _, limit in sides["ran"][2:]} == {("recompiled", 5), ("decompiled", 30)}


def test_a_functions_time_is_bounded_and_said(game, monkeypatch):
    net, _, sides = game
    monkeypatch.setattr(variations, "SECONDS", 0.0)
    assert "no variations: out of time after 0 s" in behaviour.compare(net, "game", "pick", vary=20)
    assert len(sides["ran"]) == 2, "the recorded call only"


def test_a_planner_that_fails_leaves_the_recorded_verdict(game, monkeypatch):
    net, _, _ = game
    monkeypatch.setattr(variations, "plan", lambda *a: 1 / 0)
    said = behaviour.compare(net, "game", "pick", vary=5)
    assert "1 of 1 calls behave the same." in said and "no variations: they failed: division by zero" in said


def test_recovered_layouts_are_followed_and_pointers_left_alone(tmp_path):
    first, second = (structs.ARGUMENT, 0), (structs.FIELD, (structs.ARGUMENT, 0), 4)
    facts = structs.Facts(accesses=[(first, 0, 4, "f"), (first, 4, 4, ""), (first, 8, 4, "s"), (first, 0xC, 4, "s"),
                                    (second, 2, 2, "u")])
    layouts = structs.recover([(PICK, b"", [])], lambda *a, **k: facts, lambda a: a)
    base = tmp_path / "call"
    record(base, {4: THING, 5: 0, 29: 0x80003000}, memory={THING: 0xBF800000, THING + 4: NEXT, THING + 8: 0x80002000,
                                                         THING + 0xC: 6, NEXT: 0x0009, 0x80003010: 0x41200000})
    recording = emulator.read_recording(base)
    plan = variations.plan(n64, recording, {}, ["Thing *", "void *", "u8", "s32", "f32"], layouts, PICK, "")
    assert [(t.name, t.where, t.kind, t.value_width, t.own) for t in plan.targets] == [
        ("a2", ("gpr", 6), "int", 1, True), ("a3", ("gpr", 7), "int", 4, True),
        ("argument 5", ("memory", 0x80003010), "float", 4, True),
        ("a0+0x0", ("memory", THING), "float", 4, False), ("*(a0+0x4)+0x2", ("memory", NEXT + 2), "int", 2, False),
        ("a0+0xC", ("memory", THING + 0xC), "int", 4, False)], "not a0, the null a1, or the words that hold addresses"
    for number in range(200):  # a u8 stays a u8, and a float an ordinary one
        for target, value in variations.changed(plan, 1, PICK, 1, number):
            assert value != target.now
            assert target.name != "a2" or value < 256
            if target.kind == "float":
                assert abs(struct.unpack(">f", value.to_bytes(4, "big"))[0]) <= variations.LARGEST + 1000


def test_a_change_depends_on_the_seed_the_call_and_its_number_only():
    plan = variations.Plan([variations.Target(("gpr", 4 + i), f"a{i}", i) for i in range(4)], [100])
    values = lambda *key: [(t.name, v) for t, v in variations.changed(plan, *key)]  # noqa: E731
    first = [values(1, PICK, 1, n) for n in range(20)]
    random.seed(5)
    assert [values(1, PICK, 1, n) for n in range(20)] == first
    assert first != [values(2, PICK, 1, n) for n in range(20)] and first != [values(1, PICK, 2, n) for n in range(20)]


def test_a_size_stays_a_size():
    """A game's allocator asked for -444,167 bytes instead of 460,800 differed only in how each side writes a word to an
    address the console can't."""
    plan = variations.Plan([variations.Target(("gpr", 5), "a1", 460800)])
    values = [variations._signed(variations.changed(plan, 1, PICK, 1, n)[0][1], 4) for n in range(300)]
    assert all(v >= 0 and v % 4 == 0 for v in values) and len(set(values)) > 50


def test_the_constants_are_the_ones_the_code_compares_with():
    asm = "addiu $sp, $sp, -0x18\nslti $at, $v0, 0x64\nlw $v0, 0x44($a0)\nsll $v0, $v0, 2\nlui $at, 0x42C8\n" \
          "lui $v0, %hi(D_80001000)\naddiu $at, $zero, -3\nbeqz $v0, .L80001000\n"
    assert variations.code_constants(asm) == ([-3, 100], [100.0])
    assert variations.code_constants("cmp r0, #0x25\nldr r1, [r0, #8]\nadd sp, #16\nlsls r0, r0, #24")[0] == [37]


def test_arguments_go_where_each_calling_convention_puts_them():
    assert n64.places(["f32", "f32", "s32"]) == [("fpr", 12), ("fpr", 14), ("gpr", 6)]
    assert n64.places(["s32", "f32", "s64", "u8"]) == [("gpr", 4), ("gpr", 5), None, ("stack", 16)]
    assert n64.places(["f64", "s32"]) == [("fpr", 12), ("gpr", 6)]
    assert gba.places(["f32", "s64", "u8", "s16"]) == [("gpr", 0), None, ("gpr", 3), ("stack", 0)]
    assert n64.is_address(0x80001000) and n64.is_address(0xA0001000) and not n64.is_address(0xBF800000)
    assert gba.is_address(0x02000010) and gba.is_address(0x08000101) and not gba.is_address(0x80000000)


def test_a_changed_recording_is_the_same_but_for_what_changed(tmp_path):
    record(tmp_path / "a", {4: 1, 31: 0x80000500}, {12: 0, 13: 0x3FF00000}, {THING: 0x01020304})
    before = emulator.read_recording(tmp_path / "a")
    assert n64.current(before, ("fpr", 12), 8) == 0x3FF0000000000000
    n64.vary(tmp_path / "a", tmp_path / "b", [(("gpr", 4), 4, 0xFFFFFFFE), (("fpr", 12), 8, 0x4000000000000001),
                                             (("memory", THING + 1), 1, 0xAA)])
    after = emulator.read_recording(tmp_path / "b")
    assert after.gpr[4] == 0xFFFFFFFFFFFFFFFE and after.fpr[12:14] == [1, 0x40000000] and after.read(THING) == 0x01AA0304
    assert after.gpr[5:] == before.gpr[5:] and after.pc == before.pc
    # the GBA's: r0-r14, CPSR and the frame, then the ROM's path; memory little-endian
    (tmp_path / "g.state").write_text(" ".join(["8000100", *["5"] * 15, "3f", "12"]) + "\n/my roms/a b.gba\n")
    (tmp_path / "g.mem").write_bytes(bytes(sum(size for _, size, _ in mgba.REGIONS)))
    gba.vary(tmp_path / "g", tmp_path / "h", [(("gpr", 1), 4, 9), (("memory", 0x03000010), 2, 0x1234)])
    after = mgba.read_recording(tmp_path / "h")
    assert after.gpr[:3] == [5, 9, 5] and after.read(0x03000010, 2) == 0x1234
    assert after.cpsr == 0x3F and str(after.rom) == "/my roms/a b.gba"


@pytest.mark.parametrize(("rom", "c", "verdict"), [("died", "ok", "inconclusive"), ("stuck", "ok", "inconclusive"),
                                                   ("ok", "died", "differs"), ("ok", "ok", "same")])
def test_a_gba_variation_that_only_the_c_cannot_finish_differs(tmp_path, monkeypatch, rom, c, verdict):
    from decompnet.consoles.gba.matched import headless
    base = tmp_path / "g"
    (tmp_path / "g.state").write_text(" ".join(["8000100", *["5"] * 13, "3007e00", "0", "3f", "12"]) + "\n/a.gba\n")
    (tmp_path / "g.mem").write_bytes(bytes(sum(size for _, size, _ in mgba.REGIONS)))
    limits = []

    def replay(path, calls, *, library=None, only=None, timeout=120, log=print):
        limits.append(timeout)
        return [types.SimpleNamespace(status=c if library else rom, why="", r0=1, r1=0, low=0x03007D00, memory=tmp_path / "g.mem")
                for _ in calls], {0x08000100: 3}
    monkeypatch.setattr(headless, "replay", replay)
    side = gba.Side(tmp_path / "a.gba", tmp_path / "lib", quiet, {"f": 0x08000100}, {}, {"f": "i32"})
    assert gba.check(side, "f", 0x08000100, base, hex, varied=True)[0] == verdict
    assert limits[0] == gba.VARIED_SECONDS[0]
