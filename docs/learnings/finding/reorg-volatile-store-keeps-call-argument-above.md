---
title: a volatile store keeps a call's constant argument above it, leaving the jal slot a nop
kind: finding
compiler: gcc-2.7.2-kmc -O2 -g
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 263-instruction N64 event starter, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2 -g`. Source
`A = 1; B = 1; id = f(13);` with `A`, `B` scalar externs. The target has `li $a0, 13; li $v0, 1; lui $at; sw $v0, A;
lui $at; sw $v0, B; jal f; nop`; with plain externs ours puts `li $a0` in the `jal` delay slot.

The source change, and the measured result before and after (scores, the judge used):

`extern volatile s32 A;` (the first stored global): 310 -> 0, the app's judge. reorg.c's backward scan for a slot
filler stops at a volatile store (`resource_conflicts_p`), so the argument insn cannot cross it. The decomp-repair
rule `call_arg_above_stores_extern_volatile` does this.

Failed experiments that would otherwise be repeated:

All 310, unchanged: the prototype of `f` (unprototyped, `u16`/`s16`/`s32` argument, other return types),
`B = A = 1;`, the stores inside the argument's comma expression. Volatile on `B` only: 310. A
`*(volatile s32 *)&A = 1` cast instead of the declaration: 1330.

What is controlled evidence and what is one function:

One function. The reorg rule is the pass's own; that the game declared this global volatile is inferred.
