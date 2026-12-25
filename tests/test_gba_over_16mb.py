"""A GBA game over 16 MiB, built from its export with the real luvdis: it kept 24 bits of an address, so what lies from
0x09000000 on was disassembled as the ROM's start again (luvdis_run.whole_rom)."""
import subprocess

import pytest

from decompnet import toolchains
from decompnet.consoles.gba import split
from tests.test_gba_export_names import _report, homemade, needs_arm, needs_objdiff

BASE, HIGH = 0x08000000, 0x09000000
# `low` is within a call's reach of the upper half; the data beside each is what a mirrored half would get wrong
needs_luvdis = pytest.mark.skipif(toolchains.installed("luvdis") is None, reason="needs luvdis")
GAME = """
    .4byte 0x11111111, 0x22222222
    .org 0xFFFF00, 0
    .thumb_func
low:
    push {r4, lr}
    bl high
    ldr r0, 1f
    pop {r4, pc}
    .align 2, 0
1:  .4byte high
    .org 0x1000000, 0
    .4byte 0x33333333, 0x44444444
    .thumb_func
high:
    push {r4, lr}
    bl helper
    ldr r0, 1f
    ldr r1, 2f
    ldr r2, 3f
    cmp r0, #0
    beq 4f
    movs r0, #1
4:  pop {r4, pc}
    .align 2, 0
1:  .4byte low
2:  .4byte table
3:  .4byte helper
    .thumb_func
helper:
    adds r0, r0, #0
    bx lr
    .2byte 0
    .thumb_func
odd:
    movs r0, #7
    bx lr
    .align 2, 0
    .arm
    .type fast, %function
fast:
    add r0, r0, r1
    bx lr
    .thumb
table:
    .4byte high, 0xCAFEF00D
    .ascii "the end\\0"
"""
SIZES = {"low": 16, "high": 32, "helper": 4, "odd": 4, "fast": 8}


@needs_arm
@needs_luvdis
@needs_objdiff
def test_a_game_over_16_mib_builds_identical(tmp_path, monkeypatch, capsys):
    c = ("    .global high\n    .thumb_func\n    .type high, %function\n"
         + GAME[GAME.index("high:\n"):GAME.index("    .thumb_func\nhelper:")] + "    .size high, . - high\n")
    game = homemade(tmp_path, GAME, {"high": c}, SIZES)
    at = {f["name"]: f["addr"] for f in game.B["functions"]}
    assert at["high"] == HIGH + 8 and at["odd"] % 4 == 2
    game.B["pointers"] = [game.B["symbols"]["table"]]
    objs, source = game.build_objects()[1], game.c_source
    (tmp_path / "functions.cfg").write_text("".join(
        f"{'thumb' if f['thumb'] else 'arm'}_func 0x{f['addr']:X} {f['name']}\n" for f in game.B["functions"]))
    # luvdis takes minutes to read 16 MiB of nothing: it starts at `low`, and the build has what is before from the ROM
    run = subprocess.run
    with monkeypatch.context() as patch:
        patch.setattr(split.subprocess, "run",
                      lambda argv, **kw: run([*argv, "--start", hex(at["low"])] if "disasm" in argv else argv, **kw))
        game.disassemble()

    def pieces():  # (assembled alone: the C's object is already made)
        with monkeypatch.context() as patch:
            patch.setattr(game, "c_source", lambda fn: None)
            return game.assembled_pieces()[0]

    game.build_objects = lambda: (pieces(), {})
    assert game.build(), capsys.readouterr().out  # all of it from its assembly
    game.build_objects = lambda: (pieces(), objs)
    assert game.build(), capsys.readouterr().out  # and with a function of the upper half in C
    assert game.c_source is source

    def text(name):
        return (tmp_path / "asm" / f"{name}.s").read_text()

    assert "bl high\n" in text("low") and ".4byte high\n" in text("low")
    assert "bl helper\n" in text("high") and ".4byte low\n" in text("high") and "pop {r4, pc}" in text("high")
    assert _report(tmp_path, game) == {"low": 0.0, "high": 100.0, "helper": 0.0, "odd": 0.0, "fast": 0.0}
