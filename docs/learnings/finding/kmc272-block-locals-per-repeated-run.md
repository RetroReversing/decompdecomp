---
title: Locals of a calculation done twice belong in a block around each run
kind: finding
compiler: KMC GCC 2.7.2 -O2 -mips3
evidence: observation
date: 2026-12-30
---

What the case looked like: an N64 racing game's steering function (965 instructions, `-G0 -mips3 -mgp32 -mfp32 -O2`)
does the same floating-point calculation twice, in two places, through the same named locals. Nearly every row matched;
what was left was float registers (`mul.s`, `sub.s`, `mov.s` with other `$f` registers) all through both runs.

The source change: the locals of the calculation (a record pointer, a ratio, two scale values) moved from the head of the
function into a block around each run, 880 to 95 (`fast_judge`). A local set in both runs is live in several basic blocks,
so `global.c` gives it a register after `local-alloc.c` has used the low ones. A local of one block belongs to
`local-alloc.c`, which can also tie it to the value computed from it (`div.s $f2, $f2, $f0`, then `mul.s $f2, $f2, $f8`).

The last 95 were a product of two call results: `h = h * f(a) * g(b);` written as `k = f(a); p = g(b); h *= k; h *= p;`,
with `k` the local the function next computes from `h`. The app then recorded 0. A new local in place of `k` stayed at 95.

Failed: the calculation as a `static inline` function (13920 from 9067, with other small changes in the same step: the call is expanded before the rest of the
statement), and the sums built up in place with `+=` and `*=` (3100 from 880).

One function; the reading of the allocators comes from their source, not from a controlled test.
