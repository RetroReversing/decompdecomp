---
title: stored but never loaded doubles on the stack are a local vector, one vector's statements at a time
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 53-instruction leaf: two cross products of 3-double vectors (one term zero), each written to the same 24 bytes of
stack (`sdc1` to 0, 8 and 0x10 of `$sp`, never loaded back) and added to a global vector. `-G0 -mips3 -O2`; the
project's usual `-mcpu=VR4300 -mhard-float -mfp64` group was wrong for it (even float registers only).

The source change, and the measured result before and after (scores, the judge used):

m2c split the slots into scalar `f64 sp0/sp8/sp10`, which the compiler deletes, and a search then made them
`volatile f64 sp[3]`. The saved best scored 310 (the app's standalone judge) under the right flags. A plain
`f64 sp[3]` (or a three-double record) with each vector's statements together (its values, its three stores, its
three adds to the global, then the second vector) is byte-identical.

Failed experiments that would otherwise be repeated:

Dropping only `volatile`: 310. All six values first, then each vector's stores and adds: 365. Component by component
(store, add, store, add): 2107. `M2C_FIELD(&symbol, ...)` on every access instead of a base-pointer local: 2400.
The library's families from the saved best's plain form reached 270 and no further.

What is controlled evidence and what is one function:

One function; each score above was measured with that one aspect changed.
