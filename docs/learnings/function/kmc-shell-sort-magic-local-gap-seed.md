---
title: A library shell sort: magic constant in a local and the rotated gap seed (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 90-instruction generic shell sort with a compare callback (gaps `h * 3 + 1`, `h / 3`, byte swap of two records). m2c's draft 1595, now 0.

- m2c left the division as `MULT_HI(h, m) - (h >> 0x1F)` with `m = 0x55555556` in a local: an undeclared function, so a wrong program.
  `h / 3` gives 1180; GCC hoists the constant itself and spills it (`sw $t0, 0x1C($sp)`).
- The seed `if (n > 1) { t = 1 * 2; do { h = t + h + 1; t = h * 2; } while (h < n); }` is `for (h = 1; h < n; h = h * 3 + 1) { }` (570).
  Sign: the target's guard is `slt` against h's register, the draft's an `slti`.
- The inner loop steps both record cursors beside the index, cursor first: `a -= w, b -= w, j -= h` (index first leaves two swapped `subu`, 10).
- `base + size * j`, not `j * size` (5).

decomp-repair #6665 (`magic_constant_local_divide`, `m2c_grown_multiple_guarded_do_as_for`), then the existing `goto_backward_loop`,
`late_constant_local` and `mirror_local_drop`: 1595 -> 1180 -> 570 -> 200 -> 125 -> 0. Writing the known algorithm plainly was at 15 in the first grid.
