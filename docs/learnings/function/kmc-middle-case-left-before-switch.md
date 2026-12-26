---
title: kmc middle case left before its switch
kind: function
compiler: KMC GCC 2.7.2 -O2
evidence: controlled
date: 2026-12-26
---

A 128-instruction screen fade: a three-case switch (0, 1, 5) on a halfword, no jump table. The target tests the middle case
first, `beq $v1, $v0(1), L; slti $v0, $v1, 2`, and lays the arms out in label order. KMC GCC 2.7.2
`-G0 -mips3 -mgp32 -mfp32 -O2`, the app's judge.

- The source: one `switch` with cases 0, 1, 5, each ending in `break;`, and one `return 0;` after it: 0. With `return 0;` inside
  the first case 555.
- m2c writes the pivot's arm first, `if (v == 1) { A; return 0; }`, then the rest; the library's `ladder_trace_switch` turned only the
  rest into a switch and stopped at 2150.

decomp-repair `leading_equality_guard_into_switch` (#6785) puts the guard back among the cases in label order: 2150 -> 0.
