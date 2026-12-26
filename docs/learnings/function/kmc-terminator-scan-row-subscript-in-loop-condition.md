---
title: A scan for -1 whose row address is built before the loop reads the row by subscript in the condition, with no pointer local (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 47-instruction function that measures one of two halfword lists up to a -1, the list picked from a table of 20-byte rows
(directly, or through a table of pointers to such tables). The saved best set `p = (s16 *) ((char *) T + row * 20);` and
looped on `t = i++; p[t] != -1`: 420, with the row index in `$v1` for `$v0` and the table's `lui; addiu` before the product.

Source: `extern s16 T[][10];`, `s16 i = 0;` and `while (T[row][i++] != -1);`, the second list
`((s16 (**)[10]) Q)[a][b][i++]`: 0 at the first compile (app's judge). loop.c takes the row address out of the loop itself,
which gives the target's order.

Measured on the saved best: both row expressions moved into the conditions, the table still `char T[]`, 450; the second list
alone 110; both, with the table declared as rows, 0. With a pointer local the typed rows are 715 to 3290, and a shared
inline length helper taking the pointer is 2900 or more.

The library reaches 0 from the saved best by itself: `arm_chain_web_split`, `temporary_hoist_block`,
`byte_pointer_sum_int_first` (420 -> 310 -> 5 -> 0, `prove_chain.py --families all`).
