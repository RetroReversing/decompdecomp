---
title: IDO double wrapper forwards incoming integer words
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-26
---

A 15-instruction N64 wrapper loads the two halves of a double from its second pointer using paired `lwc1`. It calls a function that takes that double followed by two `s32` arguments. It then stores both halves of the result through the first pointer using paired `swc1`. The starting draft treated the load as two single-precision arguments and stored only one single-precision result. It scored 260 on the app judge.

The wrapper leaves `$a2` and `$a3` unchanged through the call. Callers use `lh` and `lhu` to prepare the values in those registers, and place a fifth word in the outgoing stack slot at offset `0x10`. The wrapper leaves that fifth argument unused.

Declaring the wrapper and callee with double-width input and output and forwarding the integer words as `s32` scored 0. The same source with `s16` and `u16` in both prototypes scored 715. IDO homed those parameters and added sign and zero extension before the call. The comparison holds the double load, double store, argument count, compiler and flags fixed.
