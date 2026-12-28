---
title: SN GCC 2.8.1: repeated float tests keep a copied half size and a copied absolute value only with function-level locals and an early-return inline
kind: finding
compiler: SN64 GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: controlled
date: 2026-12-28
---

What the function (or case) looked like and the exact compiler and flags:
A 1160-instruction N64 box-against-box separation test (`sn-n64-281`, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp32`): nine absolute values, then fifteen axis tests, one block repeated. The target copies each value
before it tests it (`lwc1 $f0; mov.s $f2, $f0; c.lt.s $f2, $f4; bc1tl; neg.s $f2, $f2`), copies a half size that stays
in use (`mov.s $f6, $f20; add.s $f10, $f6, $f2`), and saves `$f20` and `$f22`.

The source change, and the measured result before and after (scores, the judge used):
Isolated judge, each edit undone alone in the exact source (0):
- 11815: the absolute value as `static __inline__ f32 fab(f32 x) { if (x < 0.0f) x = -x; return x; }`, or
  `return x < 0.0f ? -x : x;`. Exact: `if (x < 0.0f) return -x; return x;`. Without the early return the result and the
  argument are one value and the `mov.s` goes.
- 8824: the edge tests' two sums (`A = ..; B = ..; s = A + B;`) in locals of their own block. Exact: the same
  function-level `A` and `B` that the face tests use for the half size and the projected radius.
- 6345: the distance `l` declared in each test's block instead of once for the function.

The rule: cse rewrites a copy's uses to the first register of its class. In `A = half_x; s = A + B; .. A - gap`, `A`
becomes that first register only when it lives outside the block and is last used after `half_x` is
(`make_regs_eqv`), so the copy stays because a later test uses `A` again. The integer case is
`count-copy-kept-by-loop-variable`.

A `mov.s` of a value that stays in use therefore means: one function-level local per role, shared by every repeated
block. decomp-repair has `block_local_merge` for the scope and the rule `float_abs_helper_early_return` for the helper.

Failed experiments that would otherwise be repeated:
With block locals everywhere, five other spellings of the absolute value (a second local, tested or negated either way)
all scored the same as the plain form.

What is controlled evidence and what is one function:
Controlled: the three undone edits above, and the rule's child, which goes 11815 -> 0. One function only.
