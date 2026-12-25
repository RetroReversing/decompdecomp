---
title: IDO 5.3 -O2, a keyframe pose sampler - word locals for the keys, blended rows first key first, the phase's scale above its clamps (10103 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 361-instruction N64 function that samples a skeletal animation at a phase: for each track it finds the key whose
time holds the phase (a direct `u8` frame table, or a binary search of a `u16` time table), then blends two rows of up
to three `f32` tables (four components renormalised with a square root, three, three) by two weights. m2c shows the
search as a `goto loop_N`, the `u8` and `u16` table entries as words, and two `u16` to float conversions as `bgez`
ladders with 4294967296.0f. The project recorded it under `ido-7.1`; it is `ido-5.3` (0, and 390 under `ido-7.1` with
the same source).

What decided the match, with the isolated judge's score of the otherwise finished source when that one step is left out:

- The scale of the phase, `(f32) (count - 1)`, is a local set above the two wrapping clamps, and the product goes back
  into the parameter: 2278. In the target its `cvt.s.w` sits in the first clamp's branch slot.
- Both keys the search compares are `s32` locals read before the test: 764 with `u16` locals. A `u16` local takes other
  registers all through the function.
- The two conversions read the table inside the cast, `(f32) (u32) times[key]`: 814 with a temporary for each.
- Each blend sets the first key's row pointer first and names it first, `from[i] * w0 + to[i] * w1`: 740 with the two
  rows' set-up exchanged. m2c writes them the other way round.
- `pose->kind = anim->kind;` stands before `pose->count = 0;`: 675 the other way. as1 moves the `sb $zero` between the
  `lbu` and its `sb`, so m2c shows the zero first.
- The squared length is written in element order, x to w: 270 with m2c's order, the last square first.
- `(u32) (key + 1) == track->numKeys`, on a typed record member: 5 without the cast or with a raw offset read. Without
  the cast IDO folds the test to `key == numKeys - 1`; with the raw read the operands of the `bne` change places.
- The locals that live across the square root's call are declared in the order of their frame slots, with no pads.

Result: m2c's draft 10103 -> 0. The same route runs from the untouched draft with decomp-repair rules alone (PR 5840 there:
nine new rules beside six existing repairs).

Failed experiments that would otherwise be repeated:

- Greedy `prove_chain.py` over the existing families stops at 9263, after the ladder fold.
- Several needed steps score worse when applied: inlining the conversions 9263 -> 9958, the squares' order 55 -> 230,
  the slot-ordered declarations 10 -> 14 before the frame gaps close it to 0. A greedy run with the new rules stopped
  at 15 and then at 5, and got to 0 only when the next-index rule was applied by hand before the frame rules.
- Writing every temporary that is converted once in place, not only the halfword table entries, made the drafts of
  matched sprite drawers in the same game worse (2505 -> 2665, 33719 -> 33814).

One function is the evidence for all of it: the left-out scores are controlled changes to its known source, not tests
on other functions. That `as1` rather than uopt moves the zero store is read from the listing, not isolated.
