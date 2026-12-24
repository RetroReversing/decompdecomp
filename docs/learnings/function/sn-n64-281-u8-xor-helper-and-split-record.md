---
title: A u8 static inline xor helper gives xori tests that are not jump threaded, and split globals written as one record (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 195-instruction N64 screen state handler. It tests `table[index]->byte ^ 1` three times (`xori; beqz/bnez`), the second
and third tests with nothing but a reload between them, and it reads `0x28/0x2A/0x2C` off a materialised global address
that it also passes to calls. Judged by the app (compile_and_diff, linked bytes identical).

The source change, and the measured result before and after (scores, the judge used):

- From a typed rewrite: the test written `^ 1`, `== 1` or `!= 1` in the condition gave `li; beq/bne` and the first two
  branches were jump threaded (1835). A `static __inline__ s32` helper returning the xor gave `xori` but still threaded
  (670; 170 after the next edit). The same helper returning `u8`, used at all three tests, was exact (0). Direct
  `(u8) (x ^ 1)` casts without a helper judged 1335.
- The `return 2` tail written twice (cross-jumping merges it) instead of a `goto` into the other block: 670 -> 170.
- From the m2c draft (1320), whose casts already give `xori`: the split globals declared as one struct at the base,
  15; `t = G - 1; v = t; if (G != 0) { G = v; if (v == 0)` written `if (G != 0) { G--; if (G == 0)`, 1305; both, 0.

Failed experiments that would otherwise be repeated:

`((s16 *) base)[0x14]` for the split symbol (1320, unchanged: the record type matters); a `do { } while (0)` around the
first block (170 -> 220).

What is controlled evidence and what is one function:

One function. Why the `u8` return blocks the threading is not confirmed in the compiler source (hypothesis: the narrow
return value leaves different RTL at the two test sites).
