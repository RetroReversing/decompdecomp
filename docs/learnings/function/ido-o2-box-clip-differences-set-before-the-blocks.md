---
title: a difference tested against zero is folded unless it is set before the block that tests it (segment against box)
kind: function
compiler: IDO 7.1 and 5.3 -O2 -mips2 -G 0 -non_shared
evidence: verified
date: 2026-12-25
---

A 507-instruction N64 test of a segment against an axis-aligned box: the extremes of the two ends, six rejections, an
"entirely inside" test, then one block a plane that computes `t = (plane - z0) / dz` (0 when `dz` is 0), two crossing
coordinates, and stores `t` and the side through one of two result pointers. Exact (0 with the app's judge) under
ido-7.1 and ido-5.3, `-O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`; ido-7.1-ncc was far off (24952).

The target keeps `sub.s $fv1, ..; mtc1 $zero, $ft1; c.eq.s $fv1, $ft1` in every block. With `d = z1 - z0; if (d ==
0.0f)` in the block, uopt folds the test to `c.eq.s z1, z0` and the registers of the whole function move. These made no
difference (all the same code, 28450): `d == 0`, `!d`, `(f32) d`, the difference written in the test, a ternary, `d = z1;
d -= z0;`. `d == 0.0` compares doubles (5527, two more instructions a block). Set once before the first block, for all
three axes, the test is not folded, and uopt still subtracts in each block:

    dx = x1 - x0;
    dy = y1 - y0;
    dz = z1 - z0;
    if (minZ <= box->minZ) {
        if (dz == 0.0f) { t = 0.0f; } else { t = (box->minZ - z0) / dz; }
        hx = t * dx + x0;
        if (hx >= box->minX && hx <= box->maxX) { ..

That one step was 28450 -> 375. The rest, on typed C:

- The result pointers as arrays, `f32 *ts[2]; s16 *sides[2];`, every store through `[n]`, the early ones too. uopt knows
  n is 0 there but reads the entry from the frame; `*sides[0] = -1` keeps the parameter in a register (30140 -> 28450).
- Each arm of the larger/smaller tests on one line (`maxZ = z0; minZ = z1;`): one load moved after the box pointer's.
- One local for each crossing axis (`hx`, `hy`, `hz`), not one shared by all: two frame words. No pads are needed. The
  differences set just before the first block, not at the top: 116 -> 108, the order of the spilled members' slots.

From m2c's untouched draft (25913) `prove_chain.py` reaches 0 in 9 steps with decomp-repair's rules. The largest are
`m2c_segment_differences_named_before_clips` (25913 -> 16917), `m2c_goto_next_statement_dropped` (16917 -> 11578: m2c's
`goto block_37; } block_37:` ends uopt's block) and `m2c_addressed_slot_pair_as_array` (11578 -> 7740).
