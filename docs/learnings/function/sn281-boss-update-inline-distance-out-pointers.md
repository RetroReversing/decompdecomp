---
title: A squared distance and its difference vector stored in the frame and never read back come from an inline helper with out pointers (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 403-instruction boss update: a state `switch` through a jump table, a nested `switch` on a state counter, and one
squared distance. sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64. The saved m2c draft scored
11754. In the target the distance reads its first point through a pointer stepped to it (`lwc1 $f2, 0x24($v0); addiu $v0,
$v0, 0x24; lwc1 $f0, 4($v0)`), and `swc1` puts the three differences and the sum in the frame, where nothing reads them.

The source change, and the measured result before and after (scores, the judge used):

A typed rewrite from the target (records for the player, the boss and the positions, globals read in place, literals
inline, a local vector with an initialiser): 11754 -> 2879 on the first compile. Then three steps, each measured by undoing
it alone in the match (isolated judge; the app accepted the result as byte-identical):

- `vec_diff_squared(&obj->pos, &home, &d, &dist)`, a static inline that writes `d->x = a->x - b->x; ..` and
  `*r = d->x * d->x + ..` through its pointers: without it 2152. decomp-repair rule
  `vector_difference_squared_through_inline_out_pointers`.
- the state counter unsigned, so that the tree of `case 0, 1, 2` tests equality only (`beq v, 1; beqz v; beq v, 2`, no
  `slti`): without it 1925. The library's `unsigned_switch` makes this step.
- `void *anims[2];` declared above the initialised vector, since frame records and arrays take their slots in
  declaration order: without it 1822. decomp-repair rule `pointer_array_declared_above_initialised_vector`.

Failed experiments that would otherwise be repeated:

- The helper's body with pointer locals (`Vec3 *a = &obj->pos; f32 *r = &dist;`) in place of the inline: 2200.
- The helper on `f32 *` with subscripts instead of the vector type: 1580.

What is controlled evidence and what is one function:

The three steps are controlled in this function only. That an inline with out pointers leaves such dead stores should hold
for any helper of the kind; no second function was tried.
