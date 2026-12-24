---
title: A value compared with an array's address kept in a local assigned in the test (SN GCC 2.8.1)
kind: finding
compiler: SN GCC 2.8.1 -O2
evidence: verified
date: 2026-12-24
---

A 54-instruction save routine, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. The target loads a word
global (`lui $v1` / `lui $v0` / `lw $v1` / `addiu $v0, $v0, %lo(array)` / `bne $v1, $v0`), and `addiu` forms the array's
address after the load.

`if (G == ARRAY)` and `if (G == (s32) ARRAY)` compile with a different order (`bnel`, and the load through the other
register): 205 on the app's judge. A `char *at;` local assigned inside the test, `if (G == (at = ARRAY))`, is exact (0).
Assigning it in a statement before the `if` gives 20 (the two `lui`s the other way round), and a `static __inline__`
comparison helper also gives 20. decomp-repair rule `array_address_compare_local` writes the exact form.

The function's recorded profile was KMC GCC 2.7.2 (a range setting); the plain typed rewrite scored 1930 there and
1225 under SN GCC 2.8.1, so the profile was changed for this function only. On the way, m2c had dropped a call's
second argument (`lh $a1, 0x20($a0)` beside the first argument's `%lo`) and passed one the callee does not take.
One function.
