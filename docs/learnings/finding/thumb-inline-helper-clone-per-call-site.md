---
title: Thumb: one static inline at several call sites can need a different spelling at each (old_agbcc)
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

A 369-instruction GBA hit test inlines one helper four times (`ldsh`, `ldrb`, register rows only). Judged with the
app's standalone judge, then accepted as exact by the app.

- The target copies the call result out of `r0` and adds in place (`adds r1, r0`; `adds r1, r1, r0`; `adds r3, r1`):
  `base += *(s16 *)(base + off); if ((u16)(s32)base & 0x10000) base++; p = base;`. The test emits nothing but splits
  the block, so `base` is allocated by global.c (1850 -> 840 with the same test in all four).
- The last call (`return helper(..)`) wants the test before the sum, `p = base + *(s16 *)(base + off);`: a second
  copy of the helper for that call, 390 -> 35.
- The first call alone wants `if (b & 0x100) b++;` after `b = p[3];` (never true for a `u8`): its two references
  move `b` ahead of `e` in global.c, 35 -> 0 with a third copy.
- Also needed: `do { } while (0)` depths around the calls and the loop's step, found by judging every combination.

Failed: declared types of the byte locals, comparison operand order, mask spellings (compiled identically).

One function. The two tests are decomp-repair rules `thumb_byte_read_dead_bit_test` and
`thumb_pointer_advance_dead_test`; cloning a helper per call site is not something a repair does yet.
