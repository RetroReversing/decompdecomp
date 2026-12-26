---
title: A pointee load above a scalar global store: both sides are record members (KMC GCC 2.7.2)
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 166-instruction N64 menu page turner (`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`, the function's own profile). The target has
`lhu $v0, 0($s0); lui $at; sw $zero, %lo(G)($at); j; sh $v0, 0($s1)`, where `G = 0; *q = *p;` on `u16 *` gives the `lhu` after the `sw`.

The rule: sched.c's `true_dependence` lets a structure member at a varying address pass a scalar at a fixed one; a plain `*p` may alias
G and stays below. `q->b = p->b;` (or `*q = *p;` on one-member records) with `G = 0;` still written first is exact there.
Written the other way round, copy first, cse takes the value from an earlier read of `*p` (580).

The second step: `t = A + B;` before an `if`/`else` that only the else arm reads belongs in the else arm. The delay slot is filled with it
either way, but a block-local t gets the arm's `$v0`, the hoisted one `$a0`.

Isolated judge: 75 -> 15 (members alone), 75 -> 60 (sum alone), 0 together, either order; the app's judge agrees. decomp-repair
`pointee_copy_after_global_store_members`, `else_only_sum_into_else_arm`. Failed: the copy through a `u16` local 170, an `s32` local 60.
One function.
