---
title: A scan whose end is summed from its cursor, set after the call (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

A 67-instruction function counts the line ends of a text, allocates a word a line and stores each line's start (an N64
game). `$s1`/`$s2` exchanged from the prologue on, and `addu $a0, $v1, $v0` in the target where ours has `$s1`: the end is
summed from the cursor, not from the parameter, so the parameter has a use less and is allocated after the count.

- Plain loops (`while (p < end)`, then a `for` over a `u16` row with a `while` over the characters): saved best 846 -> 60.
- `r = f(..); p = arg0; end = p + *r;` or `end = (p = arg0) + *f(..);`: 60 -> 0. `end = arg0 + n;` keeps 60 wherever `p` is
  set, and `p` set before the call gives 456 (it then lives across it).
- The second pass on a cursor of its own instead of the scan's: 160.

decomp-repair rule `line_table_scan_and_split_for` (0 from the saved best and from m2c's draft, 1051).
