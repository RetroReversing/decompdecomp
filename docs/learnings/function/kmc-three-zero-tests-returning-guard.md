---
title: Three float zero tests: a returning guard, not a wrapped body
kind: function
compiler: KMC GCC 2.7.2 -O2 -G0 -mips3 -mgp32 -mfp32
evidence: verified
date: 2026-12-26
---

**What it looked like:** a 64-instruction N64 vector normalise. The target makes 0 or 1 of the first two tests and ands
them (`c.eq.s; bc1t; li $v0, 1; move $v0, $zero`, the same in `$v1`, `and; beql`), then branches on the third.
`sqrt.s; c.eq.s; bc1t; jal` is plain `sqrtf()`.

**What matched:** `if (x == 0.0f && y == 0.0f && z == 0.0f) return;` before the body. From the saved best, whose body was
wrapped in `if (!(x == 0.0f && y == 0.0f) || z != 0.0f) { .. }`, that one edit is 800 -> 0 (isolated judge; the app
accepted the same guard in a plainer source).

**What doesn't:** the wrapped body in any spelling, `!(x == 0 && y == 0 && z == 0)` or `x != 0 || y != 0 || z != 0`, is 800
too. `1.0 /` for the `extern f64` constant, and the length inline or in a local, change nothing.

**Controlled:** only the guard differs between 800 and 0; the pass that decides it was not traced. decomp-repair rule
`void_tail_three_zero_tests_guard_return` (#6562) makes the edit from all three wrapped spellings.
