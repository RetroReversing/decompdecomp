---
title: A vector's initialiser at its declaration keeps sw $ra second in the prologue (SN GCC 2.8.1)
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

A 160-instruction N64 camera routine had every instruction right but one: the target has `sw $ra, 0x74($sp)` directly
after `addiu $sp`, ours after four `lui`/`lw`/`addiu` of the body. The first block fills a vector on the frame with
`sw $zero`, `sw $zero`, `swc1` and block-copies it (`lw`/`sw` of three words) to a second one.

| source of the filled and copied vector | score (isolated judge) |
|---|---|
| `t.x = 0.0f; t.y = 0.0f; t.z = G; flag = 1; d = t;` | 60 |
| an empty `do { } while (0);` first, best order | 21 |
| `Vec3 t = { 0.0f, 0.0f, G };` then `d = t;` | 619 |
| `d = (Vec3){ 0.0f, 0.0f, G };` as a statement | 761 |
| `Vec3 d = { 0.0f, 0.0f, G };` at the declaration, `flag = 1;` the first statement | 0 (and in the app) |

Why, from GCC 2.8.1's public source and the scheduling dumps (not traced in SN's build): the initialiser is built in a
stack temporary and copied. store_constructor (expr.c) emits a CLOBBER of the temporary before the stores. That insn
writes nothing, but it depends on the prologue's saves, so the backward second scheduler cannot take `sw $ra` for the
store unit after a `sw $zero`: it has to schedule the clobber first, and that one is at the head of the block.

The sign: a frame vector filled with constants and one load, copied whole to another vector and not read again, with
the prologue's saves unmoved above it. The temporary's frame slot is often reused by a vector of the C, which hides it.

Library: decomp-repair rule `record_filled_through_temporary_initialiser` (#6810), 60 -> 0 in one step.
