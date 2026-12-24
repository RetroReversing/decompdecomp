---
title: Field symbols as members of one record and a separate int loop counter (SN GCC 2.8.1 -mfp32)
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -O2 -mfp32
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: an 84-instruction `void` function, an
if / else-if chain over one global record's doubles and flag, then a ten-element loop over an array of 0xC8-byte records.
`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32` (the function had been recorded under KMC GCC 2.7.2).
The target keeps the global record's address in a base register (`lui`/`addiu`, then `ldc1` 0x10 and `lw` 0x90 off it),
and zeroes the loop counter in each arm's jump delay slot.

The source change, and the measured result before and after (scores, the judge used), from the m2c draft, isolated
judge, cumulative: draft 3013; stray call arguments dropped 2360; the counter as its own `s32` in a `for` loop, not
m2c's `char *` also passed to calls, 2210; the two field symbols as members of the base record 1195; the stepped byte
pointer as a typed record array `rec[i].member` 85; float pool symbols written as double literals 0 (the app's judge
also recorded 0 for the typed rewrite).

Failed experiments that would otherwise be repeated: a typed rewrite under KMC 2.7.2 `-mfp32` scored 3150; SN GCC 2.8.1
with `-mfp64` scored 850 (`0.0` comes from the pool instead of `mtc1 $zero` twice).

What is controlled evidence and what is one function: one function.
