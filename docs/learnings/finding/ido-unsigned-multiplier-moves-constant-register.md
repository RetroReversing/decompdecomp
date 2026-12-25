---
title: One x * KU gives a held constant its register
kind: finding
compiler: IDO 5.3 -O2
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:
A 1030-instruction N64 function with many `* 0x3E8` sites, IDO 5.3 with four-case jump tables, `-O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`. Only the registers of three constants held in `$t0`/`$t1`/`$t2` differed.

The source change, and the measured result before and after (scores, the judge used):
The last `x * 0x3E8` written `x * 0x3E8U`: 105 -> 0 (app judge). decomp-repair rule `unsigned_multiplier_literal`.

Failed experiments that would otherwise be repeated:
Changing the signedness of fields or callees was never better than 105.

What is controlled evidence and what is one function:
One function. That an unsigned use is a separate constant to uopt is a hypothesis; the allocation was not dumped.
