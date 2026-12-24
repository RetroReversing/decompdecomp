---
title: old_agbcc keeps a parameter in r0 when every value after a handle resolve is a reused or global local
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 40-instruction GBA function that resolves a handle and then sets flag bytes on the result and on its parameter,
`old_agbcc -mthumb-interwork -O2`. The target keeps the parameter in `r0` throughout (`push {r4, r5, lr}`); ours
copied it to `r4`. Saved best 680, after many earlier attempts.

The source change, and the measured result before and after (scores, the judge used):

The app's judge worker; the app recorded the match. Each row removes one edit from the exact source (0):

- The resolve open-coded into function-level `u32` locals that are reused for every later temporary (one for the
  globals' addresses, loaded bytes and pointers, one for the reloc value and every constant, one for the handle). The
  version that kept a `static inline` resolve with bit-field flag writes scored 750-890.
- A zero local set at the end of both arms of the resolve's `if`; set once after the `if`: 855. Rule
  `zero_after_guard_into_both_arms` (RetroReversing/decomp-repair#5364).
- A dead bit 16 test on the `u16` handle (`if (h & 0x10000) h = 0;`); without it: 10.
- Four or more `do {} while (0)` fences on the first byte OR, found by `fence_solver.py`; none: 145, one to three: 85.

A quick check of the cause: the same source under `-ffixed-r0` (not a valid profile) is near exact, so the only thing
wrong is that local-alloc hands `r0` to a block-local value.

Failed experiments that would otherwise be repeated:

`prove_chain.py --families all --max-judged 0` on the saved best found no child under 680. A dead test that reads the
zero local before it is set also matched with fences, and was not used. `agbcc` scored above 1100.

What is controlled evidence and what is one function:

The scores are single edits on one function. That local-alloc is what takes `r0` is read from the `-dl` dump of one
source.
