---
title: an index checked against its count: two returns, in range first (KMC GCC 2.7.2, 80 -> 0)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 43-instruction N64 lookup of a string in a table of 20-byte records that returns the index or -1. The tail was
`lw $v1; move $v0, $s0; sltu $v1, $v0, $v1; beql $v1, $zero, L; addiu $v0, $zero, -1`: the result is put in `$v0` before the test.

- `if (i < n) { return i; } return -1;` gives it: jump.c turns the two returns into one conditional store into the return register itself.
- `if (i >= n) { i = -1; } return i;` 80 (the copy to `$v0` comes last), a local `r = i; if (..) r = -1; return r;` 135, `if (i >= n) { return -1; } return i;` 460,
  `i < n ? i : -1` 720.
- The table's getter, matched just before it in the ROM, called as a `static inline` function gives the frame's 8 spare bytes that the saved best made with an unused
  `volatile u64`.

Library: rule `bound_checked_result_two_returns` (decomp-repair #6420), 80 -> 75, then `goto_backward_loop` 0.
