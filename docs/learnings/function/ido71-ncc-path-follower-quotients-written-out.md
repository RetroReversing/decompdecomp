---
title: An N64 path follower is C++ (a call result times 2.0f stays `mul.s`), its quotients written out at each use
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 453-instruction N64 actor update that follows a list of points: a heading, a turn held between two limits and stepped
towards, a 4x4 matrix rebuilt from yaw and roll, one virtual call. The project's default is C, `ido-7.1` with the same
flags. It is exact under both `ido-7.1-ncc` and `ido-5.3-ncc`.

Two signs that it is C++, both in float code:

- `turn = angleDelta(a, b) * 2.0f;` is a `mul.s` by a loaded 2.0 in the target. The C front end writes `add.s` for it;
  only an integer `* 2` keeps the multiplication there. NCC keeps `* 2.0f`.
- `if (tz < 200.0f)` loads the constant after the matrix element and in `$f16`.

The source change, and the measured result before and after (scores, the judge used):

By hand, `fast_judge.py`, each step on top of the last (as C up to 132):

- the ratio of two members written out in the limit: 1826 -> 846, and not held in a local at its other use: 846 -> 161;
- the lower limit and the climb in locals of their own: 161 -> 132;
- the same source under `ido-7.1-ncc`: 132 -> 71; the virtual call as a real virtual method: 71 -> 57, only frame rows left;
- locals declared in the frame's order, with four of the arithmetic values (the slack, the step, the move, the ground
  height) as named locals: 57 -> 0. Three or five such locals do not give the target's frame.

From m2c's untouched draft the library now gets there with chosen steps, 8630 -> 0 (decomp-repair #5838:
`m2c_quotient_and_numerator_unnamed`, `m2c_two_clamps_shared_lower_goto`,
`m2c_float_statements_scheduled_early_put_back`, `m2c_float_spill_copy_named_by_slot`,
`m2c_rereads_and_results_unnamed`, and `m2c_unset_word_inside_float_matrix` widened).

Failed experiments that would otherwise be repeated:

- A greedy chain over the draft stalls at 4094. The matrix step raises the score (8230 -> 8390), and the four spill
  copies (`spB0 = var_ft4;`) are worth nothing until the last one is gone (3118, 3127, 3118, 3127, then 127).
- A local for `speed / maxSpeed`, which the target's shared `div.s` suggests, costs about 700 points: IDO shares the
  division itself.
- Assigning the heading directly in the arms that compute it, with no `bearing` local before it, is worse
  (110 -> 245 on the drafted source).

What is controlled evidence and what is one function:

The scores are measured on this one function. The widened matrix rule also lowered five of six other matched functions'
drafts of the same game; the quotient, clamp and scheduling rules have changed no other draft yet.
