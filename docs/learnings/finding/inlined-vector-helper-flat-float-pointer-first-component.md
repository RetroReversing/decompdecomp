---
title: an inlined vector helper through a flat f32 pointer leaves its first component a plain scalar
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281), -G0 -mips3 -O2 -mfp64 -ffast-math
evidence: controlled
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: functions of an N64 action game that rotate or
transform a vector on the frame and then store into records. The target treats x unlike y and z: `swc1` of y and z stand
right after their sums while the `swc1` of x comes several statements later, just before the `jal` that takes the vector;
or, after a store through a record pointer, y and z are loaded again with `lwc1` and x is used from its register.

The source change, and the measured result before and after (scores, the judge used; the isolated judge; the app then
confirmed all five functions named here): the helper takes, or sets at its head, a flat pointer, `static inline void rotate(f32 *out, f32 *in,
f32 *m)` with `out[0]`, `out[1]`, `out[2]`, in place of `Vec *out` with `out->x`. `MEM_IN_STRUCT_P` is set for a member, and for
`p[1]` and `p[2]` (an address plus a constant), but not for `p[0]`. Inlined on a frame vector, x is then a scalar at a fixed address, which
a store through a varying in-struct address cannot alias (alias.c, cse's invalidation), so only x stays in its register and moves.

| function | instructions | members | flat result pointer | app |
| --- | --- | --- | --- | --- |
| point fader over a table | 275 | 3666 | 0 | match |
| muzzle effect | 217 | 3756 | 0 | match |
| lens flare collector | 269 | 5497 | 4328 with the results only, 0 with inputs flat as well | match |

The same rule explains two single edits. A frame's tick count declared as the scalar `extern s32 D_80052774;`, not read as
`D_80052770[1]`, let the loop bound load above the float stores of another record: 340 -> 0 (310 instructions, isolated judge).
And `extern const` on a record table let a prologue `sw $s0` pass the table's read into a branch's delay slot: 940 -> 0
(376 instructions, isolated judge); on the older, raw source the same `const` changed nothing.

Library: `inline_helper_vector_flat_pointer`, `word_array_lone_element_own_extern` (decomp-repair #6731); the table is
`const_extern_read_table`. `inline_helper_matrix_row_parameter_flat` is the same rule for a matrix.

Failed experiments that would otherwise be repeated: before the pointer was tried, x was held in a local and stored by hand
after later statements. That reached 0 too, but only at one place among several (3857, 3065, 0 in the muzzle effect), so the
position had to be searched for. Writing the vector subtraction of the same function as a flat helper as well was wrong (3971).
For the 340 case, over ten forms of the last statements (temporaries, helpers, a record pointer, a merged or split loop) gave 340 or worse.

What is controlled evidence and what is one function: the members against the flat result pointer, nothing else changed, in the
first two functions. The scalar and the `const` are one function each, with that edit alone.
