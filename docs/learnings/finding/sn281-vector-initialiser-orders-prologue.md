---
title: A parameter vector written as an initialiser orders the prologue (SN 2.8.1)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:
A 125-instruction N64 object placer that passes `{0, 0, dist}` on the frame to its first call. Only the prologue's order
left: `sw $ra`, the saved registers, `sw $a2, 0x20($sp)` and the `lwc1` of the fifth argument. SN GCC 2.8.1 -G0 -mips3 -O2
-mfp32.

The source change, and the measured result before and after (scores, the judge used):
Exact judge: `Vec3 offset = {0, 0, dist};` (or `f32 offset[3] = {0, 0, dist};`) is 0. decomp-repair rule
`frame_vector_member_stores_initialiser` (RetroReversing/decomp-repair#8319).

Failed experiments that would otherwise be repeated:
The three members stored one by one in any order 510-512, through an inline setter 560-1090, the last one through a
one-line setter 410, `f32 offset[4] = {0, 0, dist}` 1817 (it clears the fourth), the initialised vector copied to another 666.

What is controlled evidence and what is one function:
One function, with every member order as a control.
