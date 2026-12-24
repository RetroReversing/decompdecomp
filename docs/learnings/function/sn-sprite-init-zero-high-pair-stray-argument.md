---
title: sn sprite init zero high pair stray argument
kind: function
compiler: sn-n64-281 -O2 -mips3
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 79-instruction N64 object initialiser (memset, field stores, a free-bit search loop), SN GCC 2.8.1
`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. The saved best (an m2c draft) scored 520.

The source change, and the measured result before and after (scores, the judge used):

The app's judge, three edits to the saved best; alone, then together (520 -> 0):

- `p[0x98] = 0; p[0x9C] = 0x10001;` as two words is one 64-bit store, `*(long long *)(p + 0x98) = 0x10001LL;`
  (the target has `addiu $v0, $zero, 0; lui $v1; ori; sw $v0; sw $v1`): 105.
- `memset(p, 0, arg2, 0x1A8)` is `memset(p, 0, 0x1A8)` (the target loads 0x1A8 into `$a2`): 475.
- Two constant stores interleaved with two stores of a computed value move below them: 715 (worse alone).

All three are the decomp-repair rule `zero_high_word_pair_stray_argument` (decomp-repair #5285).

Failed experiments that would otherwise be repeated:

`prove_chain.py --families all --combine 8` judged 400 of 1859 children and none beat 520.

What is controlled evidence and what is one function:

One function.
