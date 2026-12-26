---
title: When only one call in a function sets $v0, stores and argument moves stay before that call
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mhard-float -mfp32
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

An N64 C++ model drawer (343 instructions, flags above) with three virtual calls (`lw $v0, N($v1)`, `jalr $v0`), of
which only one has its result read. Two rows were out of place: `move $a1, $s7` stood too early and the spill store
`sw $s3, 0x38($sp)` came after the `jalr` instead of before it. Every register was right.

Read in the compiler source (sched.c `birthing_insn_p`, which reads `REG_N_SETS`) and in this function's `.sched` dump:
sched1 raises an instruction to the top priority when it is the only one that sets its register. That holds for a call
and `$v0` too. A call through a table entry declared as returning a word sets `$v0` even where the result is dropped, so
one such call elsewhere in the function takes the raise away from the call whose result is read; a copy that does have
the raise is then chosen first, working backwards, and ends up below the call.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge` scores, then recorded exact by the app:

- two unread virtual calls retyped to return nothing (`((void (*)()) m->vt[K].f)(...)`): 520 -> 0. The decomp-repair rule
  `table_entry_unread_calls_void` writes this.
- the 520 itself came from a copy that splits a spilled member pointer, `a2 = m->x6c[k]; a = a2;` (a2 used nowhere
  else): 215 -> 520, but the load then goes to a saved register and is stored from there, as in the target, instead of
  passing through the reload register `$t6`. The first step alone looks worse; the pair is exact.

Failed experiments that would otherwise be repeated:

About 1,900 forms of the pointer's assignment: other declaration orders, inline getters, a third local, a second set of
either variable, a variable shared with the count, unions, casts. All kept the 520 or were worse.

What is controlled evidence and what is one function:

One function, exact. The scheduler rule was read in the compiler source and in the priorities the dump prints.
