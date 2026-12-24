---
title: A loop's `x != K` test that the target writes as xori; bnez: `(x ^ K) != 0` or an inline predicate
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 150-instruction text-line drawer: a `for (;;)` with a `break`, testing one byte field against 9 in three places.

Written `rec->field != 9` in place, the compiler hoists 9 into a saved register and branches with `bne` (judged 1205).
`(rec->field ^ 9) != 0`, or `static inline s32 notFinal(Rec *rec) { return rec->field != 9; }` used in the three
tests, keeps `xori $v0, $v0, 9; bnez` (judged 0). A bare `(rec->field ^ 9)` as an operand of `||` still folded to
`bne`. The rule `xori_tested_equality_xor` (decomp-repair) now takes operands of `&&`/`||` and returned tests.

The same function: an `s16` parameter the body subtracts from is an `s32` parameter narrowed by the callee's
prototype (640 -> 0, the family `narrow_widening`).

One function; the other compilers were not tried.
