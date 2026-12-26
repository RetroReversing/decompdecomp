---
title: a u8 copy of a parameter keeps its mask in the argument register
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 52-instruction N64 function (a flag setter
with a small `switch`) that saves its second parameter and masks it at entry. The target has `move $s1, $a1;
andi $a1, $a1, 0xf0; beqz $a1`; the saved best had `andi $v1, $s1, 0xf0; beqz $v1`, its only two differing rows after
30 attempts.

The source change, and the measured result before and after (isolated judge, then the app's):

- before, 10: `s32 v; v = arg1; p = ..; m = arg1 & 0xF0; if (m != 0) { .. switch (x) { case 0: m = 1; ..`
- `u8 v` alone: 30
- `if (arg1 & 0xF0)` alone, `m` left to the switch: 365
- both: 0, and the app recorded the match

The mask can also be a local of its own or `arg1 &= 0xF0`, and the copy can be `s8`: all of these were exact too. What
matters is that the copy is a byte and that the mask does not share the switch's variable.

Likely reason, from reading the allocation table and the known behaviour of cse.c (`make_regs_eqv`), not from a traced
dump: a copy in the parameter's own mode that outlives it becomes the name of the value, so the `and` reads the saved
register. A QImode copy is not equivalent to the SImode parameter, so the `and` keeps reading the parameter.

Failed experiments that would otherwise be repeated: with a word copy, `arg1 &= 0xF0` (365), and a `u32` parameter (10).
`prove_chain.py --families all` had no child better than 10 (251 scored), but reached 0 from either half alone.

What is controlled evidence and what is one function: the two halves were judged apart and together on this one
function. decomp-repair rule `byte_parameter_copy_mask_tested_directly` (#6380) makes both edits in one child, which is
judged 0.
