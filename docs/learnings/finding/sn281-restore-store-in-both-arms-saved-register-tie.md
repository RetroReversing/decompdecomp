---
title: A saved flag's restore written in both arms breaks a saved-register tie (SN GCC 2.8.1)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:
A 236-instruction message dispatcher, `sn-n64-281 -G0 -mips3 -O2 ... -mfp32`. Every instruction right, `$s4` and `$s5`
exchanged everywhere (135): the parameter (14 refs over 126 insns) and the result (10 over 89) are nearly tied and
the result went first. A copy of the parameter (`s32 flags = value;`) turned the pair round but left two prologue moves
swapped (30): the copy leaves a deleted insn among the parameter moves, and the scheduler only leaves alone the unbroken
run of them at the start of the function, so a later parameter's move sinks below `result = 0`.

The source change, and the measured result before and after (scores, the judge used):
`if (*busy == 0) { result = f(..); } *busy = saved;` written with the restore in both ways out (`if (*busy != 0) {
*busy = saved; break; } result = f(..); *busy = saved;`), without the parameter copy: 135 to 0 (the app's judge). The
allocation runs before jump2 merges the two stores, so the result counts 91 insns and the parameter goes first.
decomp-repair rule `saved_flag_restore_in_both_arms` (from the 30 too).

Failed experiments that would otherwise be repeated:
All orders of the entry statements (135, or 605 with the node before the flag pointer); the result set after the first
call (135); a local or an inline helper for the ternary (110: its copy stays); `return result;` in the arm (135: a sixth
reference puts the result first again); the restore before the last call (3015); the restore in both arms with the
parameter copy kept (195).

What is controlled evidence and what is one function:
The live counts are the compiler's own dumps, before and after. One function; that a cross-jumped store counts in the live
lengths follows from the pass order. When two values are within one or two insns of a tie, look for a statement
the source has twice before adding a local.
