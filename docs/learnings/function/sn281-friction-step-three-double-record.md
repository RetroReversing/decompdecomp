---
title: A double friction step: three-double record, the length reused as the scale factor, -mfp32
kind: function
compiler: SN GCC 2.8.1 -O2 -mfp32
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 107-instruction N64 routine that takes a velocity from a global object's doubles, approximates its length with
`max * 0.9604 + min * 0.3978`, then stops or scales it and steps the object. Frame slots at 0x10/0x18/0x20 are one
3-double record; the middle member is zeroed with two `sw $zero` and negated. Exact with
`sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32` (per function; the target uses no odd float
registers).

The source change, and the measured result before and after (scores, the judge used):

Exact judge (the app's). The plain typed rewrite was 250 under the function's -mfp64 profile and 50 under -mfp32 with
a separate `k = -limit / len`; `len = -limit / len; v.x *= len; v.z *= len;` is 0.
From the m2c-based saved best (2958): one record `v` for the f64 slots and the s32 pair (1620), the two call results in
their own locals (the saved best had assigned one back over `v.x`, which is not faithful; 1160), and the signature
`(f64, f64)` instead of m2c's `(f64, f32, f64)` (488). The library's own families then reach 35; writing the quotient
into the length (rule `quotient_into_divisor_local`) 5, and `x = (f64) (e + x);` as `x += e;` 0.

Failed experiments that would otherwise be repeated:

A `static inline` length-approximation helper returning from two arms scored 707. A separate scale local is 50.
Reusing the second absolute value's local for the length (compare and both arms) is also exact when it then takes the
quotient, so which of the two names the game used is not decided by the bytes.

What is controlled evidence and what is one function:

One function. The s32-pair-as-double-member lift is on the repair list, not yet a rule.
