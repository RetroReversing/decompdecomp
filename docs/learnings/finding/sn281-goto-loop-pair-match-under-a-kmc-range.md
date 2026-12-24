---
title: an m2c goto loop under a KMC range that is SN GCC 2.8.1 code, byte-pair compares inlined
kind: finding
compiler: sn-n64-281 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

An N64 function of 94 instructions that rerolls a two-byte id until it differs from one record, then from every entry
of three tables (two of them nested). It sat in a per-function range on KMC GCC 2.7.2; it is exact under
`sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. The target's loops keep their test at the
top and jump back with `j` (`slti; beqz; ...; j L; slti`), and each compare is `v = 0; if (a0 == b0) v = a1 == b1;`.

The source change, and the measured result before and after (scores, the judge used):

The app's judge. Typed rewrite: 1390 with `for` loops (also with `for (;;) { if (i >= N) break; }`), 50 with `goto`
loops, 0 with one loop counter shared by the first and the innermost loop. The compares are a `static inline`
predicate returning `a->x == b->x && a->y == b->y`. From the m2c draft: 830, decomp-repair rule
`m2c_byte_pair_match_inline_predicate` 400, then `m2c_precomputed_loop_test_goto_loop` 0.

Failed experiments that would otherwise be repeated:

KMC 2.7.2 `-O2` stayed at 525 with the source that is exact under SN (4720 with `for` loops) and 6605 at `-O1`.
`sn-n64-272-0001` 4880 and `-0006` 1550 on the `for` form. On the m2c draft, `prove_chain.py --families all` stayed
at 830 within its 400 judged children.

What is controlled evidence and what is one function:

One function. Every one of the draft's edits was needed: the ablation without any one of them scored 260 or more.
