---
title: A slot-release loop with a u16 counter: a record cast on a scalar extern undoes the match (KMC GCC 2.7.2, 415 -> 0)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 33-instruction N64 loop over eight 12-byte slots; m2c wrote a word counter and its masked copy (`k = i & 0xFFFF`), and the
target masks the counter twice at the bottom (`andi $v0` for the bound, `andi $v1` for the body).

`u16 i; for (i = 0; i < 8; i++) { if (i != 0xFFFF) ...` is exact, 415 -> 0. How the slot is read decides whether that shows:

- `extern Slot D[];` and `D[i].h`: 0.
- m2c's byte sum, `*(s32 *) ((s8 *) &D + i * 0xC)`, with the `u16` loop: 0.
- `((Slot *) &D)[i].h` on a scalar `extern s32 D;` with the same loop: 1064.

An earlier session dropped the `u16` counter at 1064 with `D[i * 3]`. The loop kept as a word with its masks in the `for`: 500.

decomp-repair's `masked_counter_loop` reaches 0 from the saved best in one step. One function.
