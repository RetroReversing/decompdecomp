---
title: A fifth or later parameter read once loses its register race; *&param takes the note away (SN GCC 2.8.1)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

A 263-instruction N64 pool-and-search routine takes some of its parameters on the stack. With everything else matching,
two saved registers were exchanged: the parameter tested once (`if (find != 1)`) was allocated after a longer-lived
rival, the target allocates it before.

The parameter's load carries a REG_EQUIV note (its home slot in the caller's frame). `update_equiv_regs` doubles the
live length of a pseudo with such a note, so global allocation gives it half the priority. Reading it as `*&find`
makes the parameter addressed: the load has no such note and the priority is whole. Local judge: 60 -> 0, then the app's
judge: match. The same halving is why a `u16` stack parameter widened to `s32` moved the score 165 -> 75 -> 60 on the way.

Tried first, no change: declaration order, a local copy of the parameter (165: the copy takes a register of its own),
the other operand order of the test.

One function. `*&` does nothing in C and is not claimed to be the original source; something else that addresses the
parameter (a macro, a debug call compiled out) would do the same. decomp-repair rule:
`stack_parameter_compare_addressed_read`.
