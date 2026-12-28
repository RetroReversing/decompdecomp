---
title: A shifted call test is a u8 cast, and a goto-entered loop hides its weights (agbcc)
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-28
---

What the function (or case) looked like and the exact compiler and flags: a 142-instruction GBA thumb function (rays
against polygons, three nested counted loops, agbcc `-mthumb-interwork -O2`). The saved best was 55, eleven register rows
only: the reload registers of two zero stores (r0 and r2 swapped) and the base of the inner loop's pointer sum loaded
into the pointer's own register instead of r0.

The source change, and the measured result before and after (scores, the isolated judge; the app recorded 0):

| edit to the saved best | score |
|---|---|
| `(f(..) << 24) != 0` as `(u8) f(..) != 0` | 55 |
| `goto check; top: .. check: if (c) goto top;` as a `for` or `while` | 110 |
| `p = BASE; p = (s8 *) p + off;` as `p = BASE + off;` | 85 |
| cast + sum | 85 |
| loop + sum | 85 |
| cast + loop | 25 |
| all three | 0 |

`bl; lsls r0, r0, #0x18; cmp r0, #0` is a narrow test of the call's result. The cast compiles to the same instructions as
the shift, but it changes the live lengths the allocator divides by. In a plain typed rewrite (records and three `for`
loops) the shift gave 85, the ray pointer and the point pointer swapped in r6 and r7 at priorities 1.882 and 1.875, and
the cast gave 0. In that rewrite the "next" values the draft held in locals (`i + 1`, `j + 1`, `ray + 1`, computed before
the inner loops) are not in the source: written as `i++`, `j++` and `ray++` the compiler moves them there itself.
decomp-repair rules `thumb_call_shift_test_narrow_cast`, `thumb_entered_loop_while_call_narrow_cast` and
`thumb_entered_loop_while_call_narrow_cast_sum` (PR 7812); the last gives 55 -> 0 in one child.

Failed experiments that would otherwise be repeated: on the 55 with the shift and the goto loop kept, about 35 respellings
by earlier matchers (zero order, block locals, pointer types, sum order) gave 55 or worse, and `fence_solver.py` found no
plan. A guard with an early `return` in place of the first `goto` also gives 25, but the cast (25) and the sum (55) do
not help from there. In the typed rewrite, `points[poly->idx[k]]` is not strength reduced (2796), `idx = &poly->idx[k];
points[*idx]` is (85).

What is controlled evidence and what is one function: the scores are controlled; one function. That the cast acts through
live lengths is read from the allocation table, not from the compiler's source.
