---
title: KMC GCC 2.7.2: an inline forwarder keeps a frame matrix's address out of a saved register, and plain halfword reads stay behind counter stores
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A drawer with a frame matrix `f32 m[4][4]` handed to an identity call and then filled, concatenated and converted. The
target makes `addiu $a0, $sp, K` anew for the identity call and for the later uses; the plain C keeps the address in a
saved register. The same function sums six halfword members with a local into vertices and steps a scalar global
(`COUNT++`) after each vertex; the target keeps every `sw COUNT` between the vertices.

The source change, and the measured result before and after (scores, the judge used):

- Only the first call through `static inline void ident(void *m) { guMtxIdentF(m); }`: 1031 -> 0 with the rest in place.
  The parameter is a pseudo of its own, so cse doesn't share its address with the later uses.
- The halfwords read as plain `u16` (a `*c++` cursor, or `*(u16 *) ((u8 *) p + 0xB0)`) instead of members: 1350 -> 0 with
  the rest in place. A member read is MEM_IN_STRUCT_P at a varying address, which the scheduler takes as not aliasing a
  scalar global, so all the counter's stores sink below the reads; a plain read waits for each store.
- `(HILITE + INDEX)->x1` instead of `HILITE[INDEX].x1`: 1780 -> 0 in a sibling. The array form folds `%lo(HILITE)` into each
  load, the pointer sum forms the element's address once.

Failed experiments that would otherwise be repeated:

- A pointer local for the matrix, a pointer in a block of its own, and the matrix as a record: all 1031, no effect.
- `*(u16 *) &p->x0` has no effect: it folds back to the member read. The offset has to be written as a cast sum.
- The size and its negation as `s16`, or the size first in its sums, one without the other: no gain; both together match.

What is controlled evidence and what is one function:

Each score is one edit against the finished function, judged with the game's compiler, in two functions of one game. The
rules are frame_matrix_first_call_inline_forwarder, halfword_member_sums_between_counter_steps_plain and
global_array_element_members_pointer_sum (decomp-repair #7182).
