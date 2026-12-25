"""Playthroughs and the matched C (app/playthrough_check.py, consoles/gba/recording.py): the verdict on each checkpoint
from stand-in runs, recording through a stand-in for gba-recomp's window, then both on the homemade game, which needs the
pinned tools and skips without them."""

from __future__ import annotations

import os
import sys
import time

import pytest

from decompnet import consoles, toolchains
from decompnet.app import matched_play, playthrough_check
from decompnet.consoles.gba import accuracy, matched, recording
from decompnet.network import NetworkError
from decompnet.port import playthrough
from decompnet.port.readiness import readiness
from decompnet.port.wasm import play as games
from tests.test_gba_matched import (  # noqa: F401  (demo and small are fixtures)
    change_c,
    demo,
    needs_tools,
    small,
)

GBA = consoles.get("gba")
quiet = lambda *a: None  # noqa: E731


class Sides:
    """Runs made up from {frame: value}: what your C holds, what the ROM alone holds, and how each changes."""

    WINDOW, STALLS, FILLS = 2, (8,), (0x55, 0xAA)

    def __init__(self, c, rom, c_stalled=None, rom_filled=None):
        self.c, self.rom, self.c_stalled, self.rom_filled = c, rom, c_stalled, rom_filled

    def matched(self, points, *, original=(), stall=0):
        value = self.rom if original else self.c_stalled or self.c if stall else self.c
        return {n: bytes([value(n)]) for n in points}

    def rom_alone(self, points, *, stall=0, fill=None):
        value = self.rom_filled(fill) if fill is not None and self.rom_filled else self.rom
        return {n: bytes([value(n)]) for n in points}

    def locate(self, persists):
        assert persists([]) and not persists([0x08000000])
        return {"function": "move", "alone": True}


def _evaluate(memory, checks):
    results = [{**c, "actual": memory[0], "passed": memory[0] == c["value"]} for c in checks]
    return all(r["passed"] for r in results), results


def _judge(sides, frames=(10, 20)):
    milestones = [{"name": f"m{n}", "vi": n, "checks": [{"symbol": "g", "op": "==", "value": 1}]} for n in frames]
    return playthrough_check.judge(sides, milestones, _evaluate, quiet)


def _status(found):
    return [(r["name"], r["status"]) for r in found[0]]


def test_a_checkpoint_is_the_cs_to_answer_for_only_when_nothing_else_explains_it():
    right, wrong = (lambda n: 1), (lambda n: 1 if n < 15 else 7)
    found = _judge(Sides(wrong, right))
    assert _status(found) == [("m10", "passed"), ("m20", "failed")] and found[1] == {"function": "move", "alone": True}
    assert found[0][1]["checks"] == [{"symbol": "g", "op": "==", "expected": 1, "actual": 7, "passed": False}]
    # a frame or two later is the same checkpoint reached
    assert _status(_judge(Sides(lambda n: 1 if n in (12, 22) else 0, right))) == [("m10", "passed"), ("m20", "passed")]
    for why, sides in (("doesn't reach it either", Sides(wrong, wrong)),
                       ("memory the game never filled", Sides(wrong, right, rom_filled=lambda byte: lambda n: byte)),
                       ("a little later", Sides(wrong, right, c_stalled=right))):
        found = _judge(sides)
        assert _status(found)[1] == ("m20", "undecided") and why in found[0][1]["why"] and found[1] is None


def test_gba_recomps_recording_becomes_a_script_in_the_emulators_frames(tmp_path):
    file = tmp_path / "recording.log"
    file.write_text("gba-input v1\n120 3f7\n128 3ff\nnot a line\n300 3ee\n", encoding="utf-8")  # (a bit clear: held)
    read = recording.read_recording(file)
    assert read["inputs"] == "121:START,129:-,301:A+RIGHT,302:-" and read["live_events"] == 4
    assert accuracy.earlier(read["inputs"]).startswith("120:START,128:-")
    assert accuracy.later("0:A,5:") == "1:A,6:" and accuracy.earlier("0:A,5:") == "0:A,4:"
    assert recording.read_recording(tmp_path / "none")["live_events"] == 0


@pytest.mark.parametrize("how", ["stopped", "closed"])
def test_playing_in_the_window_records_a_playthrough(small, tmp_path, monkeypatch, how):  # noqa: F811
    if os.name == "nt":
        pytest.skip("the stand-in is a script")
    net, root = small
    program = tmp_path / "recomp"
    program.write_text(f"#!{sys.executable}\nimport os, pathlib, sys, time\n"
                       "print(\"decompdecomp: 1 functions run from the project's C\")\n"
                       "game = pathlib.Path(sys.argv[2])\n"
                       "pathlib.Path(__file__).with_name('played').write_text(f'{game} {game.with_suffix(\".sav\").exists()}')\n"
                       "pathlib.Path(os.environ['RECOMP_RECORD_INPUT']).write_text('gba-input v1\\n9 3fe\\n20 3ff\\n')\n"
                       "print('STATUS playing', flush=True)\n" + ("time.sleep(60)\n" if how == "stopped" else "time.sleep(0.5)\n"))
    program.chmod(0o755)
    monkeypatch.setattr(toolchains, "ensure", lambda tid, log=print: tmp_path)
    monkeypatch.setattr(toolchains, "binary", lambda tid: program)

    def stand_in(functions, address, thumb, image, out, library, **how):
        library.write_bytes(b"library")
        return {"built": ["one"], "why": {}, "results": {"one": {"params": [], "returns": "i32", "calls": []}}}

    monkeypatch.setattr(matched, "_build", stand_in)
    (root / "rom.sav").write_bytes(b"the user's save")
    result = matched_play.play(net, "game", quiet, record={"playthrough_id": "default", "name": "Mine"})
    assert result["recording"]["name"] == "Mine" and "recording your buttons" in result["message"]
    if how == "stopped":
        stopped, saved = games.stop_with_recording("game")
        assert stopped and saved["saved"]
    else:
        until = time.monotonic() + 20
        while "game" in games._recordings and time.monotonic() < until:
            time.sleep(0.05)
    assert playthrough.read(net, "game")["inputs"] == "10:A,21:-"
    game, has_save = (tmp_path / "played").read_text().rsplit(" ", 1)
    assert has_save == "False" and game.endswith("record.gba"), "a new game, and the user's save is left alone"
    assert (root / "rom.sav").read_bytes() == b"the user's save"


def test_the_page_is_told_what_can_be_done(small):  # noqa: F811
    net, _ = small
    playthrough.store(net, "game", playthrough.read(net, "game") | {"inputs": "10:A,21:"})
    with net.progress.view():
        report = readiness(net, "game")
    assert report["playthrough_check_available"] and report["playthrough_record"] and not report["playthrough_port"]
    [script] = report["playthrough"]["playthroughs"]
    assert script["check_inputs"] == "9:A,20:" and script["c_check"] is None
    with pytest.raises(NetworkError, match="no checkpoints"):
        playthrough_check.check(net, "game", log=quiet)


# ---- the homemade game ----

checks_tools = pytest.mark.skipif(toolchains.installed("mgba") is None, reason="needs the reference emulator")


@needs_tools
@checks_tools
def test_a_playthrough_made_in_mgba_verifies_against_the_demos_c_and_names_a_wrong_function(demo, monkeypatch):  # noqa: F811
    monkeypatch.setenv("DECOMP_EMULATOR", "1")
    net = demo[0]
    monkeypatch.setattr(net, "structs", lambda proj: None)
    script = "30:RIGHT,60:,180:A,182:,300:A,302:"
    run = playthrough.emulator_runner(net, "game")
    seen = run(script, [200, 400])
    offset = GBA.emulator.offset_of
    where = {name: net.symbols(1).resolve(name) for name in ("g_balls", "g_player", "g_score")}

    def word(vi, address):
        return playthrough.read_ram_value(seen[vi], address, "s32", big_endian=False, offset_of=offset)

    for vi, name, symbols in ((200, "walked", ["g_player"]), (400, "bounced", ["g_balls", "g_score"])):
        made = playthrough.record_milestone(
            net, "game", name, script, vi, [{"address": where[s], "value": word(vi, where[s]), "width": "s32"} for s in symbols],
            target="emulator", run=run)
        assert made["accepted"], made["message"]

    got = playthrough_check.check(net, "game", log=quiet)
    assert (got["passed"], got["failed"], got["undecided"]) == (2, 0, 0), got["sentence"]
    change_c(net, "move_ball", "* 15 / 16", "* 14 / 16")
    try:
        got = playthrough_check.check(net, "game", log=quiet)
    finally:
        change_c(net, "move_ball", "* 14 / 16", "* 15 / 16")
    assert [r["status"] for r in got["results"]] == ["passed", "failed"], got["sentence"]
    assert got["located"]["function"] == "move_ball" and "\"bounced\" (frame 400) is the first that fails" in got["sentence"]
    with net.progress.view():
        report = readiness(net, "game")
    assert any("Check against your C" in b for b in report["blockers"])
    saved = playthrough.read(net, "game")
    assert playthrough_check.summary(demo[1], saved)
    fewer = saved | {"milestones": saved["milestones"][:1]}
    assert playthrough_check.summary(demo[1], fewer) is None, "other checkpoints than the ones it was checked by"
    assert not (demo[1] / "build" / "playthrough-check" / "work").exists()
