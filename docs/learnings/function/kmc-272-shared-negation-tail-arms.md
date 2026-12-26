---
title: m2c's one negation tail reached by goto from both arms is a subtraction in each arm, with the arms exchanged
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 129-instruction fixed-point angle between two points: two halving loops, `sqrtf`, then an arc sine looked up in one of two arms and folded into its
quadrant. The saved best (165) had m2c's shared tail, `if (a) { v = -0x800; if (b) goto L1; goto L2; } } else { v = 0x400; if (c) { r -= 0x400; }
else { L2: v = 0x800; L1: r = v - r; } }`. The rows left were registers, `li $v0` in the target against `li $a0`, and one wrong constant (0x400, 0x800).

The change, 165 -> 0 (the app's judge):

- each arm does its own subtraction: `if (b) { r = -0x800 - r; } else { r = 0x800 - r; }` and `if (c) { r -= 0x400; } else { r = 0x400 - r; }`.
  jump2 cross-jumps them after allocation into the target's one `subu`, so each constant is a block-local value and takes `$v0`;
- the arms stand the other way round (`if (!(x >= y))`): the target lays the arm that ends in the tail last.

Both at once: the arms' own statements without the exchange scored 1110. A conditional expression, `r = (b ? -0x800 : 0x800) - r`, left an extra
`sll`/`sra` on a `s16` result (200); it is exact when the result and the callee's return are `s32`.

The draft was also wrong code: `v = 0x400` was overwritten on the way to the tail, where the target branches to the `subu` with 0x400 still in `$v0`.
Check what a branch's delay slot holds before trusting a constant in such a tail.

decomp-repair rule `m2c_shared_negation_tail_into_arms` (#6301) makes the whole change as one child. Before it, `prove_chain` found nothing better
than 165 in its first 400 of 841 variants. One function so far.
