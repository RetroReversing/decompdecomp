---
title: agbcc adjacent address arguments come from one symbol
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

A 130-instruction GBA screen set-up ends in a call given four work-RAM addresses two bytes apart. The target loads
the first from the literal pool and builds the rest from it (`ldr r0, =K; adds r1, r0, #2; adds r2, r0, #4;
adds r3, r0, #6`); m2c's four integer literals load a pool word each.

The change: `extern u8 D_K[];` and `D_K`, `D_K + 2`, `D_K + 4`, `D_K + 6` as the arguments. 1200 -> 0 under the app's
judge, nothing else changed. agbcc shares a register between symbol+constant addresses, not between integer constants.
`extern u16 D_K[];` with `D_K + 1` compiles to the same bytes. Rule: `thumb_adjacent_address_arguments_one_symbol`
(decomp-repair PR 5556). Seen on one function.
