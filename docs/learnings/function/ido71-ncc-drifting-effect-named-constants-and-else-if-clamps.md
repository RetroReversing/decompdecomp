---
title: IDO 7.1 NCC, a drifting effect update: two constant locals multiplied at run time, clamps as else-if, and one local for the first two of three clamped members
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 247-instruction N64 function that springs an effect's offset towards a centre (three wanted velocities, three
differences, three random steps, three clamps) and, for a second kind, moves it along an arc. The project's profile was
plain `ido-7.1`; the saved best was 4205. Two signs of C++: the target multiplies `50.0f` by `0.2f` at run time in every
clamp, and `0.1f * (50.0f - x)` keeps the constant as `mul.s`'s first operand (the C front end turns it round).

The source change, and the measured result before and after (scores, the judge used):

Measured in the isolated judge.

1. 4205 (4165 as the app recorded it) -> 29 at the first compile of typed source written from the target (92 under `ido-7.1` and `ido-5.3`): record
   vectors, `want` worked out for all three axes before `target = want - vel`, `+=` for every step, literals for the
   rodata floats, `range * k` with `f32 range = 50.0f, k = 0.2f`, clamps as `if (v > hi) { v = hi; } else if (v < hi -
   range * k) { v = hi - range * k; }`.
2. 29 -> 25: the frame. NCC gives each constant local a frame home, so the missing words were more named constants,
   declared above the vectors (the centre, the range, the spring factor, the arc's duration), not pads.
3. 25 -> 0: `cur = p->accel.x;` and `cur = p->accel.y;` through one local before their clamps, the third member tested in
   place. That puts the second member in `$f2` and its limit in `$f0`.

The final source is also exact under `ido-5.3-ncc`; under `ido-7.1` and `ido-5.3` it stays at 67 (the three `mul.s`
operand orders and the frame).

m2c's untouched draft reaches 0 too (5619 once written as C++), with decomp-repair #5827's rules
(`m2c_vector_difference_terms_named_first`, `m2c_lower_clamp_limit_in_place`, `m2c_clamped_vector_members_one_local`,
the widened `ido_unit_as_ncc_unfolded_double` and `member_self_update_compound`), `float_literal_global`,
`unread_spill_copies_all` and `ido_sp_declaration_order`. The compound step has to come after the clamps: taken first, a
greedy chain stops at 4737.

Failed experiments that would otherwise be repeated:

- `else { if (v < lo) { .. } }`, or a local for the limit inside the `else` block, in place of `else if`: 4 -> 4247, with
  other registers from the first statement of the function on. In an `else` that also sets the constant local it costs nothing.
- Unused locals to fill the frame (`f32 pad[1..3]`): NCC drops them, no change.
- One local for all three clamped members: 4145; for the third alone: 4165; for the first or the second alone: 25.
- Other compare operand orders, `goal.y * k` for `range * k`, a literal for one factor: all 25. `k * range`: 40.

What is controlled evidence and what is one function:

One function. A second matched C++ function of the game writes the same clamps as `else if` with the limit in place.
