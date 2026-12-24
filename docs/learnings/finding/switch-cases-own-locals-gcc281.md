---
title: Locals declared in each switch case free the registers shared names tie together
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A switch of three arms, each a loop, using the same kinds of value (loop counter, two indices read from a byte table,
two call results). Flags `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. The target kept each arm's
values in different saved registers: this compiler gives one function-level variable one register for the whole
function, so names shared between arms cannot do that.

The source change, and the measured result before and after (scores, the judge used):

Declare the locals inside each case's block. App judge: 2825 -> 0. Splitting only one case from the other was enough
(50 with all five split there; the counter of the first arm supplied the rest).

Also in the same function:
- Loops whose test stays at the top (`lbu; slt; beqz` with a `j` back) were `while (1) { if (i >= n) break; ... }`;
  `for` scored 2838 against 0 on the final source.
- A `static __inline__` predicate given two array indices, not two element pointers, computed the second element's
  address only after the first test, as the target does (4195 -> 2825).

Failed experiments that would otherwise be repeated:

Splitting one name at a time does not add up: with the counter and one call result already split, the second index
alone made it worse (1120 -> 1260), the two indices together 830, all three remaining names 0. Pointer locals for the
two byte tables at the case's top compiled identically to naming the tables.

What is controlled evidence and what is one function:

One function. The library's `branch_scalar_lifetime` and `case_temporary_split` reach 1120 from the 2825 source and
offer no child for the other three names.
