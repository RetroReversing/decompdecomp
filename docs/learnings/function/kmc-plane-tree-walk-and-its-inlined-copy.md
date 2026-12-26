---
title: A splitting-plane tree walk, and the model drawer that inlines it (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Two N64 functions that stand together, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`, both 0 in the app's judge.

**The walk** (83 instructions). A node holds two children, an axis and a limit; a leaf writes one display-list packet, any other node
visits its nearer child first. m2c's draft shares one limit test between the cases through `block_N` labels (2705; the same draft
as an `irregular` switch 2280). Written as it was meant, it is exact at the first compile:

- `switch (axis)` with the leaf's case first (it stores the cursor and returns), then 1, 0, and 2 with `default`;
- every case has its own `if (x < limit) { first = b; second = a; } else { first = a; second = b; }`. GCC cross-jumps the copies into
  the blocks m2c labelled. The same test as `x >= limit` with the arms exchanged: 625;
- the last parameter, on the stack, is `s16` (as `s32` with casts: 115).

**The model drawer** (179 instructions, best 8291). After its own packets the target repeats the walk's first level: the walk inlined, its
two calls going to the real function. With the matched body pasted in as `static inline`, called with `&gfx` and three floats
passed to its `s16` parameters: 2110. The rest was a second helper:

- the matrix block (translate, `guMtxF2L`, packet, `osWritebackDCache`, step the cursor and the heap pointer) as a `static inline`
  taking `&gfx` and the object: 0;
- the same helper without the translate and convert calls inside it: 1020;
- the block written in place: 1785 to 2595.

What the target shows for such a helper: the cursor's frame word lies **below** the three floats whose addresses are passed to a call
earlier than the walk, so something took the cursor's address before that call; and its value is stored to the frame and also kept in a
saved register over three calls.

decomp-repair: `shared_limit_compare_arms_as_switch` (2705 -> 0), `inlined_plane_tree_walk_helper_restored` and
`translation_matrix_packet_inline_helper`, then `dead_local_reuse` and `integer_pointer_sum` (8291 -> 3503 -> 880 -> 450 -> 0).

The scores are measured. Why the helper orders the frame is read from the result, not from the compiler's dumps. One pair of functions.
