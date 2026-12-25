---
title: IDO 7.1 NCC, a radar panel of box edges round an integer centre, where a member's += takes a frame word
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

`0x8028F368` in `aero-fighters-assaul` (N64, 442 instructions): a radar panel, five boxes of four vertex calls each (a fill
and four border strips), then a pulsing marker of the size a member gives. m2c's draft and the searched best (6846 after 67
attempts, recorded under `ido-7.1`) name about 30 values that the target only spills. Byte-identical under `ido-7.1-ncc`
with the flags above, and under the 5.3 NCC with the same flags (`ido-5.3-ncc`).

The sign that it is C++: `w = 16.0f * p->pulse` keeps the literal first (`mul.s $fv1, $ft1, $fv0`) where the same function's
`p->fade * 255.0f` has the member first. Both C front ends turn the literal round whichever way it is written: the whole
function typed from the target was at 10 under `ido-7.1` and `ido-5.3`, those two `mul.s` rows, on the first compile.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, the function written from the target:

| source | profile | score |
|---|---|---|
| typed version: `s32 cx = 130, cy = 88`, edges written in each call, `size = 24.0f` and `border = 2.0f` locals | both C profiles | 10 |
| the same | both NCC profiles | 64, stack rows |
| `border` written as the literal | both NCC profiles | 0 |

What the target shows of the source: `addiu $t9, $zero, 0x82; mtc1; cvt.s.w` is an integer local converted at run time (`(f32) 0x82`
is folded), and `subu` from the same `0x82` later is that local again.

Frame words under NCC, each measured by taking it out of the exact source:

- `p->pulse += dt;` (a float member): written `p->pulse = p->pulse + dt;` the frame is one word short, 81. The same two
  statements as `+=` in a source stuck at 81 gave 0.
- `f32 half = 24.0f;` as a local: the literal at each use gives 81.
- `border = 2.0f` as a local too: one word too many, 64.
- An unused `s32 pad;` changes nothing: NCC drops it.
- Later sums on the literals `0x82`, `0x58` and not on the centre's locals: 12, spill slots in another order.

From m2c's draft the library gets there alone, one `prove_chain.py` run (decomp-repair #5862's rules): 9243 -> 7206 -> 5563 -> 4225 -> 17 -> 11 -> 0. The step
to 17 writes every rounded edge out in its call; the step to 11 is three edits at once (each alone is no better).

Failed experiments that would otherwise be repeated:

- The literals of the two products as named locals (`radius = 16.0f; w = radius * p->pulse;`): 27 under the C profiles, 81 under
  the NCC ones.
- The literal second (`p->pulse * 16.0f`) under C: the same 10.

What is controlled evidence and what is one function:

The frame words and the operand order were each changed alone in the exact source. One function.
