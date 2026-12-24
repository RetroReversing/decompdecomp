---
title: A global published from *out is read before the next run of f64 stores (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 -O2
evidence: verified
date: 2026-12-24
---

An 84-instruction leaf that fills three `f64` output vectors from a record array and saves one scalar in a global.
`sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32`. The target has `ldc1 $f2` of the output
scalar ahead of the second vector's first `sdc1`, and `cvt.s.d` with `swc1` of the global after its third product.

Source change: `v = *out;` (an `f64` local) before the three stores and `G = v;` after them, in place of `G = *out;`
after them. Exact judge: 680 -> 0. A plain typed rewrite on this profile scored 685, and the saved draft under
KMC GCC 2.7.2 scored 1120.

Failed: `G = *out;` written ahead of the run scores 60 (the load sits one product late, the store moves early); one
`f64` local set in both arms of the clamp and reused scores 1095.

Also seen: `(table + index)[0xE]`, or a member array, puts the pointer first in the `addu`; `table[index + 0xE]` does not.

This is one function, not a universal rule. decomp-repair's rule `global_publish_value_read_before_stores` offers it.
