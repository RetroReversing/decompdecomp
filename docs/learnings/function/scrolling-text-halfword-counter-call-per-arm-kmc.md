---
title: KMC GCC scrolling text loop with a halfword counter and a colour call in each arm
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

A 156-instruction N64 loop that scrolls centred lines of text until the last one leaves the screen, picking the colour
by the line's last character. Written from the target as typed C (u16 line count, height and counter, `s16` scroll
position, a `for` in a `do`/`while`), it was exact at the first compile where the saved best stood at 1677.

Judged from the saved best, edits added in this order: the colour call made in each arm of the `if` (m2c stages three
argument locals and calls once) 1592; the counter `u16` instead of a word masked with `0xFFFF` at each read 1180; the
line height `u16` 1075; its masked copy dropped 150; the alpha setter's prototype `u8` instead of `s8` 0.
Left out of the exact source, each costs 940, 1010, 105, 925 and 150.

- The signs of the halfword height: the target keeps both the `andi` copy (tests, products in `s32`) and the unmasked
  sum (the product cut to `s16` for a call), in two saved registers.
- A constant byte argument loaded as `addiu $a0, $zero, 0xFF` says the parameter is unsigned, although the callee's own
  C matches with `s8` too (it only stores the byte).

decomp-repair: `m2c_comma_default_three_argument_arms`, `m2c_masked_do_while_counter_u16`,
`signed_byte_prototype_minus_one_unsigned`; `wide_local_to_halfword` and `mask_local_retype` had the other two.
