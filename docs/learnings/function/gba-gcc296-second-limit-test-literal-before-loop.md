---
title: a checksum's second 0xFFFF test reads a local set before the loop (GCC 2.96, GBA)
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 70-instruction Thumb function that sums a
buffer's halfwords and their complements, then stores each sum through a call, 0 in place of 0xFFFF. The two `movs r1, #0`
arms sit behind the epilogue, hence `-freorder-blocks`. The app recorded one of the two copies in the ROM matched with this
C; another worker matched the other copy at the same time with a different spelling.

The source change, and the measured result before and after (scores, the judge used: the isolated judge, each row one edit
on the exact source; the app then recorded 0):

| C | score |
| --- | --- |
| `limit = 0xFFFF;` before the loop, `if (a == 0xFFFF)`, then `if (b == limit)` | 0 |
| both tests written `== 0xFFFF` | 515 |
| both tests written `== limit` | 1370 |
| `p++` in the loop instead of `f(&p[i])` | 440 |
| `b += (u16)~v;` instead of `v = ~v; b += v;` | 795 |
| `s16` sums, cast at the tests | 745 |
| `n /= 2;` in the parameter instead of `m = n / 2;` | 10 |
| the exact source without `-freorder-blocks` | 1340 |

- With both tests on the literal, 2.96 loads 0xFFFF before the first test and keeps it in r4 across the call. The target loads
  it right before its own compare. In the dumps the local's set carries a REG_EQUAL note after the loop pass, and local-alloc
  has put the constant into the compare, so reload loads it there.
- `adds r5, r0, #0` behind the loop's guard is the strength-reduced `&p[i]`; a walked parameter is copied before the guard.

Failed experiments that would otherwise be repeated:

- The local set between the loop and the first test: 515, the same as no local.
- `limit++; limit--;` after the set changes nothing; the plain local is enough.
- Without the local: `-O1` with -O2's passes named and `-fno-rerun-cse-after-loop` 740, its best spelling with the shifted sum in
  a `u32` local 220; `-fno-gcse` 895 to 1300.

What is controlled evidence and what is one function: the rows are single edits on one function. Under a scratch GCC 3.0
`-O2` the version with both literals is exact too (docs/learnings/finding/gba-gcc-296-near-misses-are-gcc-30.md), so the
local need not be the original's. decomp-repair's `thumb_second_limit_test_known_constant` (#5769, #5771) makes the edit.
