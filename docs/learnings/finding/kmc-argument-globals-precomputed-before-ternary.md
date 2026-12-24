---
title: Global call arguments are loaded ahead of a ternary argument's branch unless read through an address
kind: finding
compiler: KMC GCC 2.7.2 -O2
evidence: verified
date: 2026-12-24
---

A 232-instruction HUD screen setup, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2 -g`. One call takes two word globals
in `$a1`/`$a2`, stack arguments, and a clamp written `x <= K ? x : K` as a stack argument. The target loads the two
globals (`lui $a1; lw $a1`) after the clamp's `bnez`; plain `f(c, D_A, D_B, ...)` loads them before the prologue,
because `calls.c` copies each register argument that costs more than 2 (a `MEM` of a symbol) into a pseudo before it
stores any stack argument.

The source change: read the two words through an address the compiler puts in a register first, so the `MEM` costs 2 and
stays where it is until the argument registers are loaded. Each of these was exact (scores from the standalone judge):
members of one record `D.x, D.y`, unsized arrays `D_A[0], D_B[0]`, pointer locals `*p, *q`, and
`*(s32 *)((u8 *)&D_A)`. A by-value two-word record argument was also exact but disagrees with the callee's scalar
parameters. Plain names, `(x = D_A)`, `(0, D_A)` and `*(s32 *)&D_A` stayed at 570.

Also needed: the clamp as the argument's ternary (an `if` before the call stores the stack argument ahead of it after
the branch, 770), and the `gHudMode >= 2` / `< 4` / `!= 5` ladder as a `switch` (2495 -> 1835). decomp-repair #5348.
