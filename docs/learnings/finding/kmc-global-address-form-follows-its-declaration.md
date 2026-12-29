---
title: Whether a global's address gets a register follows how the global is declared (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A 273-instruction N64 video mode set-up. Two signs in the target: a word global read three times across calls through
`lui $s0; addiu $s0; lw $a0, 0($s0)`, and a record passed to a call as `addiu $a0, $v1, -8` from the address of a member just
stored.

The source change, and the measured result before and after (scores, the judge used):

- `memory_address` (explow.c) puts a constant address in a register while cse is still to come, but a plain scalar's own
  declaration does not go through it. So `extern s32 D; .. D` is always `lui; lw %lo(D)`, and `extern s32 D[]; .. D[0]` (or a one-member record)
  gets the shared register when it is read more than once in a block.
- `extern OSViMode mode; mode.width = w; f(&mode);` lets cse make `&mode` from the member's address. The same record written
  `*(OSViMode *)(bytes + 0x9E0)`, an offset into another symbol, takes the base's address first and never does.
- `if (c) f(A); else f(B);` ends the block where `f(c ? A : B)` does not, so a register for the address does not reach back
  before it (the calls are merged again later).

Typed records alone 1710 at the first compile; the width stored in one chain 1510; the array element 1070; calls in both arms 755; the
record on its own symbol 0 (the app's judge, then the app).

Failed experiments that would otherwise be repeated:

- The width as a one-member record copied whole into the mode: 2290 and 2415.
- The three neighbouring words as one record: 2060, the second word is then read at `4($s0)`.

What is controlled evidence and what is one function:

One function, one edit at a time under one judge. The two compiler reasons are from reading the output, not from dumps.
