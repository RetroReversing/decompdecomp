---
title: Score tally: s16 helper for a loop max, member increment before a call (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 343-instruction score tally (two
straight-line bonus branches, a loop taking the max and min of a narrow call result, a class switch on a virtual call)
under the flags above. m2c's draft and saved best had duplicated stores and scratch locals.

The source change, and the measured result before and after (scores, the app's judge used): a typed rewrite scored
5281; a cast store for the first clear (`*(s16 *)((u8 *)t + K) = 0`, so the flag's load stays after it) 4276;
`while (1)` with a `break` for the loop 1590; a `static inline s32 f(s32 n) { return n >= 6; }` for the `xori`
test 1015. Then:

- the max/min loop: `if (best < v) best = v;` with `v` extended by `sll/sra` into `$v0` and copied to `$a0`. An
  `s16` prototype for the callee alone gave 870; with an `s16`-returning `static inline` wrapper around the call
  and an `s16 v`, 265.
- min/max initialisers after the first two calls, not at their declarations: 185.
- `SCORE++;` before a call whose argument is a record's address, written as the member `t->score++` (all other
  accesses kept as the cast): the argument load moves above the `sh`, 185 -> 5.
- `SCORE += quotient;` in place of a named `s16` sum: 5 -> 0.

An equivalent found by the library afterwards: with every access as the member `t->score`, declaring the tested flag
`extern s32 flag[];` also scores 0 from the 830 state (`unsized_extern_array`), and `split_read_modify_write` takes
the 5 state to 0.

Failed experiments that would otherwise be repeated: an `s16` local and `(s16)` casts on an `s32` callee (1015-1315),
`max()`/`min()` inline helpers with `s16` or `s32` parameters (1080-3185), operand order and temporaries for the sum.

What is controlled evidence and what is one function: one function.

Repairs: decomp-repair #5504 (`at_least_test_materialised_temp`, 1130 -> 830) and #5505
(`cast_increment_before_call_test_member`, 185 -> 5); the s16 wrapper is on the repair list (1798144310-dc71).
