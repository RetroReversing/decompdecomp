---
title: agbcc keeps a halfword argument's sign extension when abs() stands between the value and it
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-27
---

A GBA call `f(10, (T[i] >> 8) + 2, (u8) T[i] + 1)` with `s16` parameters and a `u16` table, 24 instructions. The target
sign-extends the second argument (`ldrh r1; lsrs r1, #8; adds r1, #2; lsls r1, #0x10; asrs r1, #0x10`) but not the third
(`ldrb r2; adds r2, #1`). Every plain spelling drops the `lsls`/`asrs` pair.

**The rule.** `combine.c` drops an extension when `nonzero_bits` proves the value already fits. A halfword shifted down by
8 is at most 0xFF, and that is remembered for a register set once, or set since the last label (`reg_last_set_label`
against `label_tick`). `abs(x)` is a second set of the value (`neg`) in a branch with a label behind it, so past the label
combine knows nothing and keeps the extension. The dumps show the jump and the label still there after combine; the final
code has neither, because the value can't be negative.

**The change.** `((u32)abs(T[i]) >> 8) + 2` with `int abs(int);`, and the low byte as `*(u8 *)&T[i]`, which shares the
entry's address and not its load: 380 -> 0 (standalone judge and the app). `s32 h = T[i]; if (h < 0) h = -h;` with
`(u32)h >> 8` gives the same bytes. decomp-repair rule `thumb_halfword_high_byte_sum_abs_extension`.

Failed: `abs()` without the `(u32)` cast (1110: the shift is `asrs`), `abs()` around the shifted value or the sum (940), a
ternary on the table read itself (910, folded away), `if (h < 0) h = 0;` and `h += 0xFF` (the extension goes), about 2,600
combinations of a `static inline` helper's parameter, local and return types on a `u16`, `s16` or `volatile` table. With
a `volatile` table the extension that shows up is the third argument's, not the second's: a misleading lead.

One function. That its author wrote `abs` is a guess: any second set of the value in a branch that combine proves dead does it.
