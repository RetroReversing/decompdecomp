---
title: A step beside a matched look-alike: the look-alike's typed C plus one member is exact under old_agbcc
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

What the function looked like and the exact compiler and flags: a 171-instruction Thumb step of a GBA game's script
player, right after the 167-instruction step of `gba-script-step-typed-rewrite-names-old-agbcc.md` and 76% like it
(`similar.py`). It tests the same halfword timer and flag words, then adds a signed halfword of the command to the
command pointer. The project builds with agbcc; this function is old_agbcc `-mthumb-interwork -O2`.

The source change, and the measured result (isolated judge, then an exact trial applied in the app):

| source | agbcc | old_agbcc |
|---|---|---|
| tuned statement draft | 310 | 310 |
| the look-alike's typed C, the command with a third `s16` member, stepped by `command + 1` | 885 | 800 |
| the same, stepped by `(u8 *) command + 6` | 385 | 0 |

- `adds r0, #8` for the target's `adds r0, #6`: a struct of three halfwords has size 8 here, since agbcc rounds a
  struct's size up to 4 bytes. Step such a pointer in bytes. `__attribute__((packed))` is no way out: it splits every
  halfword load into two `ldrb` (3045).
- The project's own compiler scored the right C 75 worse than the tuned draft, as it did for the look-alike. Judge a
  typed rewrite under the other agbcc before tuning it.

The draft also reaches 0 without a rewrite, under old_agbcc: `thumb_copied_halfword_zero_test_inline` (310 -> 45),
`thumb_global_row_base_in_index_local` (45 -> 15), `paired_integer_lifetimes` (5), `equality_operand_swap` (0). The
first two are decomp-repair rules made from this function (decomp-repair #7828).

Failed experiments that would otherwise be repeated, from the draft at 280 (its table rows already right): the timer
decrement on the memory field (505), and the flag byte read straight into its long-lived local (825).

What is controlled evidence and what is one function: every score is one function's.
