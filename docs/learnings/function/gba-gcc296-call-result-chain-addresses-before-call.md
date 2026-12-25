---
title: A call's result stored to two far members, addresses made before the call; a fence against a reused zero (GCC 2.96, GBA)
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -fno-strict-aliasing
evidence: verified
date: 2026-12-25
---

What the function looked like: a 78-instruction Thumb record loader with `p->a = p->b = f(p->c);` on a global record. The
target makes both member addresses before the call and keeps them in saved registers: `add r5, r0, r3; add r4, r0, r2; bl;
str r0, [r4]; str r0, [r5]`. The saved draft was 2825.

The source change, and the measured result (isolated judge; the app then recorded 0):

| C | GCC 3.0 (scratch build) | GCC 2.96 |
| --- | --- | --- |
| plain typed C | 0 | 1595 |
| only `do { g = G; } while (0);` around the record's reload | | 1615 |
| only the two addresses in locals before the call | | 1900 |
| both | | 0 |

Why: 2.96 keeps the record in a saved register and adds after the call. Also, a halfword member stored from a comparison
leaves an unused word zero, which cse reuses for a later `q->z = 0;`, so the zero waits in a saved register through the calls
between. The first cse pass stops at the loop's end note, and the zero is made where it is used.

Failed experiments: neither edit helps alone, so a search that keeps only improvements drops both. `prove_chain --families all`
from the plain C stopped at 940.

decomp-repair: `thumb_call_result_chain_addresses_before_call` makes both edits at once.

What is controlled evidence and what is one function: each edit was removed alone from one source. Levers for GCC 2.96, not the
original's C ([gba-gcc-296-near-misses-are-gcc-30](../finding/gba-gcc-296-near-misses-are-gcc-30.md)).
