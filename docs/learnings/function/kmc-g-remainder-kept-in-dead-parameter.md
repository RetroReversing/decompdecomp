---
title: KMC -g, a remainder kept in the parameter it was computed from (register rows only)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

offroad-2 func_8003AF08 (105 instructions), gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g. A `u32` parameter is reduced
modulo 100, then its last digit is taken. The target writes the digit into the parameter's saved register
(`subu $s0, $s0, $v0`); a separate `s32 r` local put it in `$a2`, four register rows (score 20).

The source change, and the measured result before and after (scores, the judge used):

`r = (s32) arg2 - E;` with later reads of `r` -> `arg2 = (s32) arg2 - E;`, reading `arg2`: 20 -> 0 (the app's judge).

Failed experiments that would otherwise be repeated:

decomp-repair's `dead_parameter_reuse` and `dead_param_inplace_reuse` give no child here, and a full `prove_chain`
over all families (554 children) found nothing better. Queued as a repair request.

What is controlled evidence and what is one function:

One function.
