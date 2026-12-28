---
title: agbcc signed test of a u16 copy lengthens an old value's life past a global's address
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-28
---

A GBA setter of 72 instructions, saved best 50, only registers wrong: it stores a byte parameter to a halfword member
behind a global pointer (`ldrh r5, [r2]; strh r3, [r2]; adds r4, r1, #0; cmp r3, #0`), adds one when it is not zero,
compares the member with its old value and then runs two flag loops, the second bounded by a byte read again behind the
global. The target has the old value in r5 and the global's address in r4; the draft had them the other way round.

Two edits, each worse alone, exact together (app judge):

- The rotated loop (`i = 0; if (i < g->n) { do { ..; i += 1; } while (i < g->n); }`) as a `for`: 50 -> 785 alone. The
  exit test's address gets a pseudo of its own, copied from the first; the copy (`adds r4, r5, #0`) is there until both
  take r4.
- The test through a signed copy, `u16 n = arg; g->state = n; s16 t = n; if (t != 0) g->state = n + 1;`: 50 -> 205
  alone. The compare still comes out as `cmp r3, #0`, but in the allocation table the old value now lives 17
  instructions instead of 13, so its priority falls from 0.154 to 0.118, below the address's 0.129, and the address is
  allocated first and takes r4.

Rule: when a short-lived value beats a long-lived address to the lower register by a little (`passes.py` prints both
priorities), look for a narrowing or sign test inside the short value's life. Its instructions are combined away but
still count in the life.

Failed, none better than 785 with the `for`: `(s16)n != 0` written as a cast in the test (no local), the old value as
u16, s16, s32 or u32, a pointer to the member, `+= 1`, and a `switch` on the parameter. A `static inline` setter stopped
at 680 (`u16` parameter) and 340 (`s16`).
`do { if (arg != 0) .. } while (0);` also gives 0 (fence_solver.py), but it is scaffolding. old_agbcc judged the
draft the same (50).

One function. decomprepair rule `thumb_halfword_state_signed_test_reread_bound_for` offers both edits as one child.
