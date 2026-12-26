---
title: Path followers with an inlined list insertion, and a member read back as a factor (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Three neighbouring functions of an N64 game's path code (329, 662 and 636 instructions; saved bests 9779, 18484 and
20236, all m2c drafts). Each was written once from the target with the record types of the matched functions around it,
and was exact by its second or third compile. Scores are the byte judge's.

What the last points were:

- **A block written twice with its own frame array.** Two copies of a list insertion, each computing `addiu $aN, $sp, 0x38`
  ahead of its guard and copying the value into a scratch register after it, are one `static inline` helper called twice
  that owns the buffer and the counter. Written out twice over a shared array: 2170. With the helper's value parameter
  `s32`: 575. With `s16`: 0.
- **One local per use.** A call result used twice in an arm, and a difference tested by a ladder, each as a local of its
  own block instead of the function-level ones: 205 -> 80 -> 0.
- **A tested member loaded twice around a guarded block** (`lhu n; j; sh $zero, m` on one path, `lhu n` on the other, then a
  shared `bnez`): the early return after the block is written on both paths, `if (c) { ..; if (n == 0) { ..return; } } else if
  (n == 0) { ..return; }`. One copy after the block: 600. Both: 0.
- **`li $v1, 100; mult` with `$v1` stored to a member later:** `p->time = 100; f(.., x * p->time / p->total)`. With the literal in
  the product GCC expands it into shifts: 1065. With the member: 0.
- **`swc1` to the frame with no reload:** members of a local vector (`d.x = b.x - a.x`), not float temporaries: 8895 -> 6012.

decomp-repair: `stored_constant_factor_read_back`, `paired_append_loop_postinc_for` (#6793),
`returning_test_after_guard_into_both_paths` (#6805). The one-local-per-use step is found by the shipped families
(205 -> 0). The repeated block as an inline helper and the frame vectors named by unread stores are on the repair list.

These are three functions of one game: evidence of what this compiler does with these shapes, not controlled tests.
