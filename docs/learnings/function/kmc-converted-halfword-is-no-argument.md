---
title: A halfword left in $a0 by its conversion is not an argument after a float (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 78-instruction N64 function that converts
three halfwords to floats, blends them with three more and passes the result on, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32
-O2`. The third halfword is loaded into `$a0` (`$v0` and `$v1` hold the other two) and only moved to the FPU; m2c passed it
as the second argument of the last call, `f(F, x, p, q)`.

The source change, and the measured result before and after (scores, the judge used), all in the app's judge:

- the argument dropped from the call and the prototype: 825 -> 735 (decomp-repair rule
  `converted_scratch_argument_after_float_dropped`, #6559);
- then the members read in place, no halfword locals: 0 (`field_pointer_local_read_again`).

Written once with typed records, `f(F, &p->x, &p->z)`: 0 at the first compile.

Failed experiments that would otherwise be repeated (an earlier worker's): the loads hoisted into locals with the
argument still there (1415), that local as `s32` (870).

What is controlled evidence and what is one function: the scores are one function's. After a leading float in `$f12` the
next argument is in `$a1`, so `$a0` is never an argument there; that is the calling convention.
