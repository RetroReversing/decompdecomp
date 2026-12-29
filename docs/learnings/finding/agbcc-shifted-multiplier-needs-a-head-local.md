---
title: agbcc keeps a multiply by 0x180 only when the constant is a local set at the function's head
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A GBA path interpolation, 246 instructions, scales table entries: `(tab[a] * 0x180) >> 8`, four times. The target makes
the constant and multiplies (`movs r5, #0xC0; lsls r5, r5, #1; muls r0, r5; asrs r7, r0, #8`), then makes it again for
the second pair of products. Ours had no `muls`: `lsls r0, r1, #1; adds r0, r0, r1; asrs r4, r0, #1`.

**The change.** `s32 scale = 0x180;` at the function's head and `(tab[a] * scale) >> 8`: 4422 -> 0 (standalone judge; the
app accepted the same C with the local set in the first statement). decomp-repair rule `thumb_shifted_multiplier_head_local`.

**What we think decides it** (read from the output, not traced in the dumps). A literal, or a local set in the products'
own block, is visible to the passes that fold a multiply and a shift, which leaves `* 3 >> 1`. From another block the
constant is only a register. The local then has few uses over a long life, gets no hard register, and reload makes it
again wherever a low register is free: that is why the target repeats the `movs`/`lsls` pair.

Failed: the literal (4422), the local set in the products' block just before them (4452), above the `if` in front of them
(3325: it gets a high register), `constant_in_local_multiplier` and `thumb_record_size_in_multiplier_local` (no better
than 4422).

In the same function an `s32` copy of the `s16` angle shared by both pairs of products (`a = prev; .. a = next;`) put the
table address and the angles in each other's registers: 2887, and 0 with the `s16` locals used directly or one copy a pair.
What got there from a best of 3692 was a typed rewrite with the matched neighbour's records, not edits of the draft.

One function; the rule makes no child without the repeated constant in the target.
