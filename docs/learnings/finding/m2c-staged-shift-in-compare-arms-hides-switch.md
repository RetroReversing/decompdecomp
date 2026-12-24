---
title: Staged shifts in compare arms hide a switch, and a goto loop keeps its test at the top
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 100-instruction text box drawer: an m2c draft saved under `gcc-2.7.2-kmc` (1815), exact under SN GCC 2.8.1. The
loop tests at the top and ends in `j`, which the `for`/`while` forms tried did not give under SN 2.8.1 (they rotate
the test), so the draft's `goto` loop stayed.

The source changes, from the saved best judged under SN 2.8.1 (2388), with the app's exact judge:

- m2c staged `v = y << 0x10;` in each arm of its compare tree (the compiler's delay slots) and passed `v >> 0x10`
  to the call. Writing `(s16) y` at the call and dropping the staged statements and the shared label gives 1440,
  and the compare tree then reads as a `switch` (170).
- The narrow accumulator `t = y + h; y = t; if (c) { y = t - 3; }` loads `h` with `lhu`. With `h` in a word local
  first it is `lw`, and `y` as `s16` (not `u16`) drops an `andi` (120).
- The address local set above the first call belongs below that call and the load after it (0).

decomp-repair rules `m2c_staged_shift_compare_arms`, `staged_sum_copy_back_compound`,
`address_local_after_call_and_load`, with `embedded_if_tree_switch` and `wide_local_to_halfword`.

A hand-typed version also matched; it needs `do { y += 4; } while (0);` in the arm without a row, without which
`y` and the parameter swap saved registers (145). One function, not a controlled test.
