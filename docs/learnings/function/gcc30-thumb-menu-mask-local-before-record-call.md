---
title: GCC 3.0 Thumb: a menu handler whose flag mask sits in a saved register, and its sibling's block-scoped row pointer
kind: function
compiler: gcc-3.0-gba -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

Two menu handlers of one GBA game (232 and 234 instructions), written once from the target with typed records, a `switch` on the
menu's row and early `return`s. m2c's drafts stood at 4494 and 19840; the last steps of each were these.

**First handler** (4875 at the first compile):
- *Both arms end in the same call pair* (`movs r0, #0x75; b` to a shared `bl; adds r1, r0, #0; adds r0, r4, #0; movs r2, #1; movs r3, #1`,
  the constants after the copies): the second result has a local too, `a = text(1); b = text(2);` in each arm and
  `show(a, b, 1, 1)` after them. With the call nested in the arguments the constants are loaded first. 4025 -> 3615 (`thumb_picked_argument_call_result_in_arms`).
- *`movs r5, #0xf; ands r3, r5; cmp r3, r5` where ours has `ands r3, r2; cmp r3, #0xf`, and every long-lived value one register
  lower (the work area's address in `r7`, not `r8`):* the mask is a local set **before** the call that fills the record, `mask = 0xF; read(i, &e);
  if ((e.flags & mask) != mask)`. 3615 -> 390. Set after the call it is kept in `r2` (3465); written as a literal or as a
  4-bit field the compare takes the immediate. decomp-repair rule `thumb_flag_mask_local_before_filling_call`.
- *The work buffer's pointer in `r6`, loaded before the copy call that precedes its first use:* assign it before that copy, `p =
  work.header; copy(name, e.name, 23); read(i, 0, 128, p);`, and use the same local for the next field (390 -> 0, `thumb_buffer_pointer_set_before_previous_call`). It
  conflicts with an address that dies in that call, which moves it on from `r4`.

**Second handler** (4805 at the first compile, 1600 with `row++`/`row--` in the arms of the cursor's test and the callee reading the member
just stored, `p->index = row->index; p->id = id(p->index);`):
- *`adds r5, r2, #0; muls r5, r3, r5` for a row's address where ours multiplies in place:* each `case` has a row pointer of its own,
  declared in its block (1600 -> 1265). One function-level pointer is allocated globally and does not take the product's register.
- *`adds r2, r1, #0; muls r2, r3, r2; ...; str r1` where ours stores first:* the pointer is initialised in its declaration, before the
  statement that stores the same index (1265 -> 0). `readback_store_barrier` in decomp-repair reaches the same bytes.

**Failed:** `-fno-gcse` for the first handler (3615 -> 4760); a chained `row = &rows[p->mode = p->cursor]` and a cursor local set after the
declaration (1265).

**Evidence.** Both are exact in the app's judge; each statement above is one function's measurement.
