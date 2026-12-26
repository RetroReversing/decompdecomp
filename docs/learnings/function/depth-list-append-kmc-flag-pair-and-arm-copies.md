---
title: A depth-list append with a switch on the record's kind - float `!=` chain, averages and a parameter copy per arm (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 219-instruction N64 append to a list sorted by depth (the function's own profile, `-G0 -mips3 -mgp32 -mfp32 -O2`): a `switch` on the
record's kind finds a position five ways, an unset one is told by a float sentinel, and a 12-byte record is stored.

The source change, and the measured result before and after (scores, the judge used; `fast_judge.py`, then `compile_and_diff`):

Written once with a typed record per arm: 110, and 0 with the sentinel's three stores in the order y, x, z. Every step below is
needed; the last column is the score when it alone is left out of the finished source.

| edit on m2c's draft (5425) | left out |
| --- | --- |
| a halfword read m2c typed as a pointer (`(s16) M2C_FIELD(p, void **, 4)`) as the `s16` it is | 2200 |
| `a = 1; if (x == K) a = 0; b = 1; if (y == K) b = 0; if ((a & b) && ..)` as `x != K && y != K && ..` | 850 |
| an arm that tests a member reads the parameter through its own copy (`addu $s0, $s1, $zero` in the branch's slot) | 806 |
| three word symbols at one scaled index as a record array | 770 |
| `(s32) (t + (t >> 0x1F)) >> 1` as `(a + b) / 2` | 670 |
| the kind a `u16` parameter | 150 |
| the differences taken in place (`x -= cam.x`) | 130 |

Repairs: decomp-repair #6815; with it the saved draft goes from 5425 to 0 by library steps.
