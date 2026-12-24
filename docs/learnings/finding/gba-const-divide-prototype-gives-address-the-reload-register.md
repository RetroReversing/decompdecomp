---
title: an attribute const prototype on a GBA divide call makes the loop reload a global's address as the target does
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
families: none
fix: In a loop that calls an unsigned divide helper by its address name (libgcc's udivsi3), declare the callee `__attribute__((const))`; a one-row `ldr r0, =G` versus `ldr r3, =G` difference at the loop top is this.
---

What the function (or case) looked like and the exact compiler and flags:
A 314-instruction bank loader, `agbcc -mthumb-interwork -O2` (the compiler map's profile for this part of the game;
`old_agbcc` left 240). Its last loop reads a global pointer, calls the divide routine and stores through a record
pointer. Only one row was left: the target loads the global's address into `r3`, ours into `r0`.

The source change, and the measured result before and after (scores, the judge used):
`extern u32 sub_ADDR(u32, u32) __attribute__((const));` instead of the plain prototype: 10 -> 0 (app judge). Writing
`x / 1000` makes the same libcall-like code but names `__udivsi3`, which does not link in this split.

Other steps of the same match, each measured alone on the typed rewrite (one function): the size sum staged as
`{ u32 t = bytes + 0xC; ofs = src->f; need = t + ofs; }` (1434 -> 569), the second use of `*data` written as
`*data` rather than a block pointer local (84 -> 75), and the record address written `(Pair *)(i * 8 + (s32) m)`
with `m` a local for the table (89 -> 10). `prove_chain` (families all) reached 75 from 509 and stopped on time.

Failed experiments that would otherwise be repeated:
The address held in a user variable (`G **gp = &D;`) gets a register of its own and is far worse (1260-1660). A
`__attribute__((const))` with `old_agbcc` was not tried.

What is controlled evidence and what is one function: one function. The explanation (the loop pass hoists the
address once the call cannot change memory, then reload rematerialises it in a spill register) is a hypothesis.
