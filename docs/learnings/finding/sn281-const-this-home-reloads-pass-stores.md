---
title: GCC 2.8.1: a parameter declared `T *const p` lets reloads of its stack home pass stores
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function looked like: a 142-instruction N64 C++ method whose object pointer has no saved register: `sw $a0,
0x88($sp)` in the prologue and four `lw $t0, 0x88($sp)` in the body. Two instructions (`andi; sh` of a flag clear) stood
on the wrong side of an `addiu $s0, $sp, 0x28`.

The source change: the parameter as a constant object, `u8 *const o`, which is what `this` is in a C++ method. 180 -> 0
(the app's judge). decomp-repair: `spilled_pointer_parameter_const_object`.

Why: a parameter declared const is unchanging, and so is its stack home. The scheduler lets a load of unchanging memory
pass any store, so the second scheduler is free to order the reloads differently. `const T *p` is another thing: it
marks what `p` points at (const-pointee-loads-scheduled-above-prologue-saves.md).

Failed experiments: with the plain parameter, a `do { } while (0)` fence, statement orders and a local for the address
gave 60 at best. The fence must go when the const is added: with both, 60.

What is controlled: the one word `const` moves the score between 180 and 0. One function.
