---
title: SN GCC 2.8.1: a libm ldexp with bitfield sign edits, the old sign read above the DBL_MAX store
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp32
evidence: verified
date: 2026-12-29
---

What it looked like: a 102-instruction libm `ldexp(double, int)` under SN GCC 2.8.1 `-O2 -mfp32`. The double is viewed
through `union { f64 d; struct { u32 sign:1, exp:11, mhi:20, mlo; } s; u32 w[2]; }` (`srl 20; andi 0x7ff`,
`and 0x800FFFFF | k << 20`, `srl 31; sll 31`). The constants are pool reads (`*(f64 *) 0x13A0C0`; literals gave
"refers to .rdata+0x0 where the ROM's code has no address").

Source changes, saved 6740, judged by the app's judge:

- Sign carried over DBL_MAX: `{ u32 sg = u->s.sign; x = DBL_MAX; u->s.sign = sg; }`, not `x = DBL_MAX; u->s.sign =
  u->s.sign;` (340 -> 0: the target's `move $v0,$v1` before the mask). Rule `self_field_copy_held_across_store`.
- Underflow zero: `x = 0; u->s.sign = sign;`, not two `u->w[n] = 0` stores, which forward the zero into the sign edit
  (1190 -> 0). Rule `union_word_pair_zero_to_object`.
- The huge-value block is one labelled block reached by `goto` from the infinity path.
- The profile needs `-mfp32`; under `-mfp64` the same source is 15.

Failed: an inline `copysign` taking doubles or union pointers (339 to 2090 in this form).

One function: both rules are controlled on it only.
