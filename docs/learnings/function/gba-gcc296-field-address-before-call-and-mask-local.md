---
title: GCC 2.96, a call's result through a field address formed before the call, and halfword bits cleared mask first (GBA)
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 94-instruction Thumb handler that moves a list cursor on held keys: flags tested on a halfword of a record, one word of the
record stepped and clamped, or set from one of two calls, then some key bits cleared. Two arms sit after the epilogue in the
middle, so the profile is GCC 2.96 with `-freorder-blocks`. The app recorded it and its copy at another address matched.

The source change, and the measured result before and after (scores, the judge used; isolated judge, then the app recorded 0):

| step from m2c's draft | score |
| --- | --- |
| the draft without `-freorder-blocks` | 3660 |
| the draft with it | 1975 |
| the record's pointer read from `extern void *D_X;`, not a literal address | 1745 |
| `{ s32 *to = &p->cur; *to = f(p->list); }` at both calls | 520 |
| `{ u16 *at = &g->keys; s32 mask = -0xF1; mask &= *at; *at = mask; }` | 0 |

- `adds r4, r1, r2; bl f; str r0, [r4]`: the field's address is formed before the call. `p->cur = f(..)` forms it after the call, so
  the record's pointer needs a saved register for the whole function: most of the 25 register rows were this one thing.
- `movs r2, #0xF1; negs r2, r2; ands r2, r1; strh r2`: a word-sized mask that takes the result. `g->keys &= ~0xF0` loads 0xFF0F from
  the pool.

Failed experiments that would otherwise be repeated:

Named record members in place of m2c's casts, with the plain assignments, stay at 1745. The mask in a word local but with no pointer
for the address is 35, the two registers exchanged, both as `keys &= mask` and as `mask &= keys; keys = mask`. A 4-bit bit-field
cleared to 0 is a byte access (`ldrb`, `movs #0xF`). Before the last two edits, the global
re-read at every use, with no local for it, is 2380 (1745 with one), and the draft at `-O1` is 4570 (1975 at `-O2`).

decomp-repair rules `thumb_call_result_field_address_before_call` and `thumb_halfword_field_clear_mask_first`, after
`thumb_pointer_global_literal_as_symbol`, go from the draft to 0 in three steps.

What is controlled evidence and what is one function: each row of the table is one edit on the same source. It is one function and
its copy; which pass orders the address and the call was not read in the compiler's source.
