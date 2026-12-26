---
title: A float zero made again in every arm is a chained store, not a shared local (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 109-instruction leaf: four `if` arms compare differences of two float vectors with a small limit, set flag bits in a
`u16` global and clear two members of the first vector. The target has `mtc1 $zero, $f0` in each arm, then two `swc1`.

- Two separate stores `p[2] = 0.0f; p[0] = 0.0f;` compile to `sw $zero` (an earlier worker's 2000).
- One function-wide `f32 zf = 0.0f;` gives `swc1`, but a single `mtc1` in the prologue and `$f4` in every arm (540).
- `p[0] = p[2] = 0.0f;` in each arm is exact (0): the chain's value goes through a float register, and it stores the inner
  target first. A block-local `{ f32 z = 0.0f; p[2] = z; p[0] = z; }` in each arm is exact as well.

`prove_chain.py --families all` found nothing below 540 from the saved best. decomp-repair rule
`float_zero_local_store_pairs_chained` (#6486) now makes the change in one child.
