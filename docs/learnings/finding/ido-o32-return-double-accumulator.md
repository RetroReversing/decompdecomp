---
title: IDO double product accumulator and O32 stack argument
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-26
---

A 28-instruction N64 scalar math helper cached a double product across a call and multiplied it by the converted result. The draft returned the final multiplication directly. The target reused the accumulator as the first source and destination of `mul.d`, then used `mov.d` in the return delay slot to copy it to `$f0`.

The draft also declared two unused integer parameters between two doubles and a float. Subtracting the target's frame size of `0x20` from the float's `lwc1` offset of `0x30` identifies incoming offset `0x10`, immediately after the two double arguments. Removing the unused parameters moved the load from `0x38($sp)` to `0x30($sp)` and changed the app judge score from 226 to 225.

With the signature corrected, assigning the product to the accumulator before returning scored 5. IDO used the converted call result as the first source of `mul.d` in both operand orders of the plain assignment. Using `*=` before returning reproduced the target operand order and scored 0. Returning the compound expression directly or assigning the call result to a local before using `*=` also scored 0. Inlining the first multiplication or computing the call argument before the first product made the result worse.

The plain-assignment probe isolates the final operand order on this function with the same compiler and flags. The repair-generated source also scored 0 on the same judge.
