---
title: SN GCC 2.8.1: a call result handed to a second call through a static inline helper
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: observation
date: 2026-12-29
---

A 140-instruction N64 function (`sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`) makes the
pair `r = f(a, b); g(p, r);` in two arms. The target has `move $a0,$s1; move $s0,$v0; jal g; move $a1,$s0`; the plain
statements give `move $s0,$v0; move $a0,$s1`. Those were the only differing rows (score 20).

The source change: `static inline s32 h(void *p, s32 a, s32 b) { s32 r = f(a, b); g(p, r); return r; }` and
`r = h(p, a, b);` at both sites. Judged 0; with only one of the two sites rewritten, 10. decomp-repair rule
`call_result_consumed_inline_helper` (#8126).

Failed experiments, all compiling to identical instructions: the call nested in the argument, a comma in the first
argument, the result typed as a pointer or `u32`, unprototyped callees, `do { } while (0)` around either statement,
`register`, another type for the first argument.

This is one function. That the scheduler orders the inlined parameter and return copies differently is a hypothesis.
