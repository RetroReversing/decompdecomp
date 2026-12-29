---
title: KMC GCC: an element one before a computed index, `img[w * h - 1]`, as the pointer sum `*(img + w * h - 1)`
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What it looked like: the last pixel of an image, loaded in the target as `addu $a1, $a1, $a0; lbu $t2, -1($a1)`, the
sum in the pointer's own register. The draft's `img[w * h - 1]` compiled to the same instructions with the sum in the
product's register (`addu $a0, $a0, $a2; lbu $t2, -1($a0)`), and three constants loaded far below (`li -0x7D0`,
`li 0x7D0`, `li -0x12C`) then sat in other registers and one was scheduled early: 265, all registers and order.

The source change: `*(img + w * h - 1)`. fast_judge 265 to 0. `(&img[w * h])[-1]` and `*(&img[w * h] - 1)` are 0 too.
What they share is that the product is added to the pointer first and the -1 after it.

Tried without effect: keeping the constants in `s32` or `s16` locals set at seven places, and every order of the
statements around them. The registers that differed were the constants', but the cause was the load above.

One function's exact match (N64, 366 instructions). The library rule is `computed_index_minus_one_as_pointer_sum`.
Related from the same session: `if (x % (3 - v))` is `v = 3 - v; if (x % v)` when only the registers of the divide
differ (15 to 0, rule `remainder_difference_divisor_in_place`).
