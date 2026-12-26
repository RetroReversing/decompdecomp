---
title: A two-value range test on a byte member is two equalities
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 96-instruction N64 function that frees a slot of a table of 0x2C-byte records by its state byte. The saved best (170) had
every instruction but one: the target copies the loaded byte with `andi $a0, $v1, 0xff` in the slot of the range test's
`beqz` (`addiu $v0, $v1, -5; sltiu $v0, $v0, 2`), and the later compares with 10, 5 and 6 read the copy.

Source change: `(u32)(p->state - 5) < 2U`, m2c's spelling, back to `p->state == 5 || p->state == 6` (170 -> 0, the app's
judge). `p->state >= 5 && p->state <= 6` and `(u8)(p->state - 5) < 2` are exact as well; the `(u32)` form is not.

A grid of 448 spellings (the state in place or in a local, four range tests, four second tests): the `(u32)` range test stays at
170 in place and with a `u8` local; an `s32` or `u32` local stays at 170 whatever the tests; a `u8` local is exact with the three
exact range tests, and an `s16` one with some second tests under all four. Earlier agents' separate pointers and base
copies gave 770 to 1715.

Controlled: decomp-repair `range_test_member_equality_pair` makes the one edit from the saved best and the judge gives 0.
One function. `range_test_equality_pair` is the same step for a local.
