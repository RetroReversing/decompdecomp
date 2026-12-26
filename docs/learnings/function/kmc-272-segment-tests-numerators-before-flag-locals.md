---
title: KMC GCC 2.7.2 -O2: 2D segment intersection tests, both numerators before the divisor's test and the tests as flag locals
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Two N64 leaves, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2` (the functions' own profile, no change), each stuck in the
thousands on m2c's draft (1131 and 2684) and exact at the first compile of a typed rewrite:

- one intersects two 2D segments given as eight floats (76 instructions);
- one tests a movement against a wall moved out by a radius (116 instructions): it first fills a `f32 pts[8]` with the
  wall's two ends (x and z, elements 0, 2, 4, 6), then does the same intersection.

What the target shows: every `mul.s` before the `c.eq.s`, only the two `div.s` after it; `c.eq.s` on the divisor twice
with `addiu $v0, $zero, 1; bc1f; ..; addu $v0, $zero, $zero` for each and an `and`; the same pair for `c.le.s` against
1.0 and 0.0. The source:

- all six differences in locals, then `tNum`, `denom`, `sNum`, then the tests;
- `ok1 = denom != 0.0f; ok2 = denom != 0.0f; if (ok1 & ok2)`, and `ok3 = (t <= 1.0f) & (0.0f <= t); if (ok3)`: `&`,
  not `&&`. A matched neighbour (the third copy of the test) already had this shape: read it first.
- the hit point written from the parameters' records again (`out->z = a->z + t * (b->z - a->z)`): the store to `out->x`
  makes GCC load the z fields again.

Edits undone or applied alone, by the app's judge (`fast_judge`; the matches confirmed by `compile_and_diff`), from the drafts:

- 76 instructions: numerators staged above the test 1131 -> 311; a local of its own for the first one 20; the two
  parameters the draft reduces in place (`arg6 -= arg4`) as locals 0. The flag spelling changes nothing here.
- 116 instructions: numerators 2684 -> 1359; the frame array 1644 alone, 950 with the search's `(void)&temp;` statements
  dropped too (they kept temporaries in memory); the flag locals, the fences and a split of one reused temporary: 0.

Library: decomp-repair #6470 extends `guarded_quotient_numerators_staged_before_test` to the flagged test and adds
`frame_scalars_every_other_word_array`. With them `prove_chain --families all` takes both drafts to 0.
