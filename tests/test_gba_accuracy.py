"""Check pictures, state and sound for the GBA (consoles/gba/accuracy.py): the matched C against mGBA, with the ROM alone
as control. The parts first, on homemade numbers; then the three checks on the homemade game (projects/demo-gba-play),
right and with a wrong constant, which needs the pinned tools and skips without them."""

from __future__ import annotations

import json
import math
import struct
from array import array
from pathlib import Path

import pytest

from decompnet import consoles, toolchains
from decompnet.app import accuracy as shared
from decompnet.app import picture_check, sound_check, state_check
from decompnet.consoles.gba import accuracy, emulator
from decompnet.network import NetworkError
from decompnet.port import sound_compare as sc
from decompnet.port import state_log
from decompnet.port.readiness import readiness
from tests.test_gba_matched import (  # noqa: F401  (demo and small are fixtures)
    INPUT,
    build_demo,
    change_c,
    demo,
    needs_tools,
    small,
)

GBA = consoles.get("gba")
quiet = lambda *a: None  # noqa: E731


def test_the_console_offers_the_three_checks_and_n64_keeps_its_own():
    assert {"pictures", "state", "sound"} <= GBA.emulator_checks and GBA.accuracy is accuracy
    n64 = consoles.get("n64")
    assert n64.accuracy.ABOUT is None and (n64.accuracy.OURS, n64.accuracy.REFERENCE) == ("the port", "the console")


def test_moments_leave_room_for_the_window_and_mgba_gets_each_press_a_frame_later():
    chosen = accuracy.moments(6000, 30)
    assert len(chosen) == 30 and chosen[0] == 60 and chosen[-1] + accuracy.WINDOW < 6000
    assert accuracy.moments(5, 30)[0] >= 1
    assert accuracy.later("30:RIGHT, 60:,70:A+B") == "31:RIGHT,61:,71:A+B"


@pytest.mark.parametrize("wrong, found", [(["c"], ("c", True)), (["b", "d"], ("d", False))])
def test_bisection_names_the_function_whose_switch_removes_the_difference(wrong, found):
    functions = [{"name": n, "vram": i} for i, n in enumerate("abcde")]
    persists = lambda off: bool({functions[i]["name"] for i in range(5) if i not in off} & set(wrong))  # noqa: E731
    got = accuracy.bisect(functions, persists)
    assert got == {"function": found[0], "alone": found[1]}
    assert accuracy.bisect([], persists) is None
    assert accuracy.bisect(functions, lambda off: True) is None, "switching everything off keeps it: not the C's"


def test_state_is_read_little_endian_and_only_from_the_games_memory():
    dump = bytearray(emulator.DUMP_SIZE)
    struct.pack_into("<I", dump, emulator.offset_of(0x03000010), 0x11223344)
    regions = state_log.parse_regions("n 0x03000010 4\nrom 0x08000000 4")
    assert accuracy.capture(bytes(dump), regions) == {"n.+0x0": 0x11223344}


def _tone(hertz: float, loud: int, seconds: float = 3.0, late: float = 0.0) -> sc.Track:
    pcm = array("h")
    for i in range(int(seconds * 65536)):
        t = i / 65536 - late
        v = int(loud * math.sin(2 * math.pi * hertz * t)) if t >= 0.5 else 0
        pcm += array("h", [v, v])
    return sc.Track(65536, pcm, {65536: len(pcm) // 2})


def test_sound_ignores_the_machines_loudness_and_a_frames_timing_but_not_another_note():
    rom, console = _tone(440, 1000), _tone(440, 3200)
    reference = accuracy.level(console, rom)
    assert abs(max(reference.pcm) - 1000) < 30, "mGBA's louder mix is brought to the player's"
    same = accuracy.judge(reference, rom, _tone(440, 1000, late=1 / accuracy.FRAME_RATE))["result"]
    assert same["differences"] == 0 and same["same"] == same["sounding"] > 0
    other = accuracy.judge(reference, rom, _tone(1200, 1000))["result"]
    assert other["differences"] and other["first"]["kind"] == "spectrum"
    louder = accuracy.judge(reference, rom, _tone(440, 3000))["result"]
    assert louder["first"]["kind"] == "loudness", "the gain comes from the ROM alone, never from the C"


def test_a_finding_names_its_function_and_the_two_sides():
    assert shared.located_sentence(None) is None
    assert "Switching f to the ROM's own code" in shared.located_sentence({"function": "f", "alone": True})
    assert "more than one" in shared.located_sentence({"function": "f", "alone": False})
    first = {"frame": 9, "key": "p.+0x0", "address": 0x02000000, "console": "1", "port": "2"}
    said = state_check._sentence(first, {"side": "your C", "reference": "mGBA", "located": {"function": "f", "alone": True}})
    assert said.startswith("Frame 9: p.+0x0 (0x02000000) is 1 in mGBA and 2 in your C. Switching f")


def test_the_page_is_told_what_is_compared(small):  # noqa: F811
    net, _ = small
    with net.progress.view():
        report = readiness(net, "game")
    assert report["pictures_available"] and report["state_available"] and report["sound_available"]
    assert report["accuracy"]["reference"] == "mGBA" and "matched C" in report["accuracy"]["pictures"]


def test_without_mgba_the_check_says_how_to_get_it(small, monkeypatch):  # noqa: F811
    net, _ = small
    monkeypatch.setenv("DECOMP_EMULATOR", "0")
    with pytest.raises(NetworkError, match="install mGBA"):
        picture_check.check(net, "game", 900, "", log=quiet)


# ---- the homemade game, checked ----

checks_tools = pytest.mark.skipif(toolchains.installed("mgba") is None, reason="needs the reference emulator")
FRAMES = 900


@pytest.fixture
def game(demo, monkeypatch):  # noqa: F811
    monkeypatch.setenv("DECOMP_EMULATOR", "1")
    net, root, rows, _, _ = demo
    monkeypatch.setattr(net, "structs", lambda proj: None)
    return net, root, rows


def _checks(net, regions: str) -> dict:
    return {"pictures": picture_check.check(net, "game", FRAMES, INPUT, log=quiet),
            "state": state_check.check(net, "game", FRAMES, INPUT, regions, log=quiet),
            "sound": sound_check.check(net, "game", FRAMES, INPUT, log=quiet)}


REGIONS = "balls g_balls 0x80\nscore g_score 4\nseed g_seed 4"


@needs_tools
@checks_tools
def test_the_demos_own_c_passes_all_three(game):
    net, root, _ = game
    got = _checks(net, REGIONS)
    assert got["pictures"]["differ"] == 0 and got["pictures"]["compared"] == accuracy.PICTURES
    assert got["state"]["differences"] == 0 and got["state"]["frames"] == accuracy.STATES
    assert got["sound"]["differences"] == 0 and got["sound"]["sounding"] > 20
    assert not any((root / "build" / kind / "work").exists() for kind in ("pictures", "state", "sound"))


@needs_tools
@checks_tools
@pytest.mark.parametrize("function, old, new, seen", [
    ("move_ball", "* 15 / 16", "* 14 / 16", ("pictures", "state", "sound")),
    ("beep", "0xC000 | note", "0xC000 | (note - 300)", ("sound",)),
    ("draw_board", "y % 5", "y % 3", ("pictures",)),
])
def test_a_wrong_constant_is_caught_and_its_function_named(game, function, old, new, seen):
    net, root, _ = game
    change_c(net, function, old, new)
    try:
        got = _checks(net, REGIONS)
    finally:
        change_c(net, function, new, old)
    for kind, summary in got.items():
        wrong = summary["differ"] if kind == "pictures" else summary["differences"]
        assert bool(wrong) == (kind in seen), kind
        if kind in seen:
            assert summary["located"]["function"] == function, kind
            assert f"Switching {function} " in summary["sentence"], kind
    if "pictures" in seen:
        shown = got["pictures"]["differing"][0]["file"]
        assert picture_check.image_path(root, shown) is not None
    if "sound" in seen:
        clip = next(d["clip"] for d in got["sound"]["list"] if d["clip"])
        assert all(sound_check.clip_path(root, clip, side) for side in ("console", "port"))
    assert json.loads(picture_check.results_file(root).read_text())["pictures"]


@needs_tools
@checks_tools
def test_the_reference_emulators_sound_log_is_the_length_of_the_run(game, tmp_path):
    _, root, _ = game
    emulator.run(root / "rom.gba", 120, audio_log=tmp_path / "sound")
    heard = sc.read_log(Path(tmp_path / "sound"))
    assert heard and {b.hz for b in heard} == {65536} and 115 <= heard[-1].vi <= 119
    assert abs(sum(len(b.pcm) // 2 for b in heard) / 65536 - 120 / accuracy.FRAME_RATE) < 0.05


# ---- a game that copies memory it never filled ----

MEMO = "memo g_memo 4 4\nscore g_score 4"


@pytest.fixture(scope="module")
def leftovers(tmp_path_factory):
    yield from build_demo(tmp_path_factory.mktemp("unfilled"), "UNFILLED", unfilled=True)


@needs_tools
@checks_tools
def test_what_the_game_never_filled_is_named_and_a_wrong_c_beside_it_still_caught(leftovers, monkeypatch):
    """The demo's `remember` copies three locals it never filled: they hold what earlier calls left on the stack, which
    C built for this computer leaves differently. The check used to name `remember`, whose C is right."""
    monkeypatch.setenv("DECOMP_EMULATOR", "1")
    net = leftovers[0]
    monkeypatch.setattr(net, "structs", lambda proj: None)

    got = state_check.check(net, "game", FRAMES, INPUT, MEMO, log=quiet)
    assert got["differences"] == 0, got["sentence"]
    unfilled = {u["key"] for u in got["unfilled"]}
    assert unfilled and unfilled <= {"memo[1].+0x0", "memo[2].+0x0", "memo[3].+0x0"}

    change_c(net, "remember", "v * 3", "v * 5")  # wrong, in the one word of the copy the game does fill
    try:
        got = state_check.check(net, "game", FRAMES, INPUT, MEMO, log=quiet)
    finally:
        change_c(net, "remember", "v * 5", "v * 3")
    assert got["first"]["key"] == "memo[0].+0x0" and got["located"]["function"] == "remember"
    assert {u["key"] for u in got["unfilled"]} == unfilled
