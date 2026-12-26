---
title: A hoisted 0xFFFF and an andi/beq after a call are the lost test of a callee declared void (KMC GCC 2.7.2, 400 -> 0)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 165-instruction N64 task scheduler whose best differed only in four missing instructions of its last loop:
`ori $s3, $zero, 0xFFFF` before it, and `andi $v0, $v0, 0xFFFF; beq $v0, $s3, <next>; nop` right after a `jal`.

The draft declared that callee `void` and wrote `f(p);`, so nothing of the test was left in the C. The callee returns a
`u16` id, 0xFFFF for none: `if (f(p) != 0xFFFF) { rest of the block }` with `u16 f(void *);`. 400 -> 0 in one edit
(app's judge). The rows name the call: it is the `jal` just before the `andi`.

Failed before: the same guard on the *next* call's result, `if ((u16) cost != 0xFFFF)`, 930.

decomp-repair rule `discarded_call_lost_none_id_guard_u16` (#6453) makes the edit from the saved best. One function.
