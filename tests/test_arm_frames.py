"""A Thumb frame over 508 bytes, written as `sub sp` for m2c (arch/arm_frames.py). The assembly is made up."""
import pytest

from decompnet import seeds
from decompnet.app.engine import briefs
from decompnet.arch import arm_frames

from .test_overlay_drafts import network  # noqa: F401

LARGE = """\tthumb_func_start sub_08000100
sub_08000100:
\tpush {r4, r5, lr}
\tldr r4, _08000130 @ =0xFFFFFDE4
\tadd sp, r4
\tmovs r0, #0x00
\tbl sub_08000200
\tadd r4, sp, #0x018
\tadds r0, r4, #0x0
\tbl sub_08000200
\tmovs r3, #0x87
\tlsls r3, r3, #0x02
\tadd sp, r3
\tpop {r4, r5}
\tpop {r0}
\tbx r0
_08000130: .4byte 0xFFFFFDE4
"""


def test_the_prologue_and_epilogue_of_a_large_frame_are_written_as_immediates():
    fixed = arm_frames.large_frames_as_immediates(LARGE)
    assert "\tpush {r4, r5, lr}\n\tsub sp, #0x21C\n\tmovs r0, #0x00\n" in fixed
    assert "\tbl sub_08000200\n\tadd sp, #0x21C\n\tpop {r4, r5}\n" in fixed
    assert arm_frames.large_frames_as_immediates(fixed) == fixed


def test_instructions_scheduled_between_the_load_and_the_add_stay():
    asm = LARGE.replace("\tadd sp, r4\n\tmovs r0, #0x00\n", "\tmovs r0, #0x00\n\tadd sp, r4\n")
    assert "\tpush {r4, r5, lr}\n\tmovs r0, #0x00\n\tsub sp, #0x21C\n\tbl" in arm_frames.large_frames_as_immediates(asm)


def test_a_nitro_style_listing_is_read_too():
    asm = (LARGE.replace("ldr r4, _08000130 @ =0xFFFFFDE4", "ldr r4, =0xfffffde4")
           .replace("add sp, r4", "add sp, sp, r4").replace("add sp, r3", "add sp, sp, r3"))
    assert "add sp, r" not in (fixed := arm_frames.large_frames_as_immediates(asm))
    assert "sub sp, #0x21C" in fixed and "add sp, #0x21C" in fixed


@pytest.mark.parametrize("change", [
    ("\tmovs r0, #0x00\n", "\tadds r0, r4, #0x0\n"),                 # the register is read afterwards
    ("\tmovs r0, #0x00\n", "\tpush {r4}\n"),
    ("\tmovs r0, #0x00\n", "\tstr r4, [sp, #0x000]\n"),
    ("\tmovs r0, #0x00\n", "\tbl _call_via_r4\n"),
    ("\tmovs r0, #0x00\n", "\tcmp r0, #0x0\n\tbeq _08000120\n\tadd r4, sp, #0x4\n_08000120:\n\tadds r0, r4, #0x0\n"),
    ("movs r3, #0x87", "movs r3, #0x88"),                             # the way out frees another size
    ("\tadd sp, r3\n", ""),                                           # no way out
    ("\tmovs r3, #0x87\n", "\tmovs r3, r5\n"),                        # a size this can't tell
])
def test_anything_unsure_leaves_the_assembly_as_it_is(change):
    asm = LARGE.replace(*change)
    assert asm != LARGE and arm_frames.large_frames_as_immediates(asm) == asm


@pytest.mark.skipif(not seeds.available(), reason="m2c is not installed")
def test_m2c_reads_the_frame():
    asm = LARGE.replace("\tbl sub_08000200\n\tmovs r3", "\tbl sub_08000200\n\tldr r0, [sp, #0x018]\n\tbl sub_08000200\n\tmovs r3")
    draft = seeds.generate_from_asm(asm, "sub_08000100", "gcc-3.0-gba")
    assert draft and "void sub_08000100(void)" in draft


def test_a_draft_made_without_the_frame_is_made_again(network, monkeypatch):  # noqa: F811
    net, proj, fn = network

    def key(asm):
        return net._draft_plan({**fn, "asm": asm}, proj)[0]

    small = LARGE.replace("\tadd sp, r4\n", "")
    now = [key(asm) for asm in (LARGE, small)]
    monkeypatch.setattr(briefs.arm_frames, "large_frames_as_immediates", lambda asm: asm)
    assert [a == key(asm) for a, asm in zip(now, (LARGE, small))] == [False, True]
