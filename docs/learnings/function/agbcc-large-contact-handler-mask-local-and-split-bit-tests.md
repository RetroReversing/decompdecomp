---
title: agbcc loads a clear mask before its global when the mask is a local, and a two-bit test split in two lands in the variable's copy
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A 978-instruction GBA contact handler (a `switch` with a jump table on a record's kind byte, a counted loop over an
item table in most arms), best 41940 after many small edits. Written once from the listing with the matched
neighbours' records (`u32` bit-fields for the state word, plain `for` loops, `items[i].member` at every use) it had
38 differing instructions of 711, all of two kinds. The function returns `s32` and falls off its end, which keeps `r0`
unused in the arms without a call.

- The state word cleared in seven places, `ldr r2, =0xF0033C33; ldr r3, =G; ldr r1, [r3]; ands r1, r2`: the mask comes
  before the address. `*(u32 *)&G &= K;` loads the word first, in either operand order, through a union member,
  an `s32` view or a volatile one. `mask = K; *(u32 *)&G &= mask;` is the target. The seven sites share one
  function-level local: a local of its own block for each swaps `r1` and `r2` (46 rows, worse). 38 -> 22, 685 in the app.
- `flags & 0x90` in two loops, `movs r1, #0x90; mov r2, sb; ands r2, r1`: the result is in the copy of the variable.
  One mask puts it in the mask's register. `(flags & 0x10) || (flags & 0x80)` (and `!(..) && !(..)`) is joined into one
  `ands` again, with the operands the target's way round. 685 -> 0.

Rules: `thumb_word_mask_set_before_global`, `thumb_two_bit_mask_test_split` (decomp-repair PR 7905); the first then the
second give the exact function from the typed rewrite. Seen on one function.
