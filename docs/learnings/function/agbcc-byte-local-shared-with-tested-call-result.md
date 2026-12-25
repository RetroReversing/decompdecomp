---
title: a status byte's local takes the next call's bit-tested result, as a word
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-25
---

A 55-instruction GBA function that polls a serial chip's status twice, then tests a bit of two later status reads. The
target widens the third call's result into a saved register before the test (`lsls r0, r0, #0x18; lsrs r4, r0, #0x18;
movs r5, #0x02; ands r4, r5`) and saves `{r4, r5}`; ours masks `r0` without widening it and saves only `r4`. m2c wrote
that call inside the test, `if (f() & 2)`, and declared the first result's local `u8`.

The source change, scored by the app's judge (saved best, m2c's draft: 390):
- `s32 v` for `u8 v` alone: 390.
- `v = f(); if (v & 2)` alone, the local still a `u8`: 45 (the widened value goes to `r0`, not `r4`).
- Both: 0. Its twin was exact with the same source.
Rule `thumb_call_bit_test_shared_word_local` (decomp-repair #5644) offers the two as one child.

What did not help: under GCC 2.96 (`camelot-gcc`), the compiler of much of the same game, the draft scores 760 and the
exact C 825 with `-freorder-blocks`; giving the fourth call's result to the local as well scored 310; a local for the mask 70.
The fourth call stays inside its test, `!(2 & f())`.

One function (and its twin); why the byte local loses the saved register was not traced in the compiler's dumps.
