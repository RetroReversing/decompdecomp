---
title: agbcc two bit-fields flipped in both arms, r0 kept free by a missing return
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A 98-instruction GBA path walker: it tests whether an object stands inside the box of its path's current point, steps
the point's index forwards or backwards, and at either end turns round by flipping two 2-bit direction fields. The saved
best was 810 after nine attempts, with 72 register rows. Signs in the target: `lsls #0x18; lsrs #0x1e; eors` with one
`movs r3, #1` for two flips, `pop {r1}; bx r1`, and no instruction that writes r0.

A typed rewrite from the listing was exact at the first compile (0 under agbcc, also with `-fprologue-bugfix`; 400 under
old_agbcc; the app's judge). What it changed against the saved best:

| step from the saved best | score |
|---|---|
| the invented `return arg0;` dropped: a non-void function that falls off its end keeps r0 live | 600 |
| + the copies of the two parameters dropped | 500 |
| + `p->f ^= 1` on 2-bit fields for the staged masks and shifts, and the byte's mask test as `p->f == 1` | 210 |
| + the step and both flips written in each arm, no `goto` (cross-jumping merges them) | 0 |

- The flips alone are worse from the best (810 -> 970), and worse again (555 against 500) until the mask test reads the
  field too.
- The record must be larger than a word: through a view of two bytes agbcc read the fields with `ldr` (880 against 555).
- Declared `void`, the matching source scores 895.

From m2c's draft the library now gets there alone: 3695 -> 3010 (`thumb_void_pops_r1_returns_word`) -> 625
(`thumb_byte_field_flip_bitfield`) -> 0 (`m2c_two_goto_tails_nested_arms`), decomp-repair #7884. The gotos first is
worse (3010 -> 3105).

One function; that r0 stays free because the function falls off its end agrees with the matches behind
`thumb_returned_parameter_falls_off_end`. Why a record of one word is read with `ldr` (the record's own machine mode) is a
hypothesis, not read in the compiler's source.
