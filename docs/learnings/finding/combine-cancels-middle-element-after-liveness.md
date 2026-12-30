---
title: a pointer stepped in a loop and never read is an element whose value cancels (SN GCC 2.7.2)
kind: finding
compiler: SN GCC 2.7.2 (sn-n64-272-0001-as0004), -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-30
---

What the function looked like: an N64 ribbon drawer of 375 instructions. A loop works out a slope at each point from its two
neighbours (`prev = i - 1; next = i + 1;`, both clamped). Before the loop the target copies the array's address into a temporary
(`move $t0, $s3`) and adds one element to it on every turn (`addiu $t0, $t0, 0xc`), and nothing ever reads it. Ours had neither
instruction, and 30 rows of registers followed from that.

The cause: a pointer that is stepped but has no reader in the C is removed by the flow pass, so writing one gains nothing. The
reader has to be alive in flow and gone after it. The slope was the sum of the two steps around the point,
`(a[i].y - a[prev].y) + (a[next].y - a[i].y)`: the loop pass makes a stepped pointer for `a[i]`, and combine, which runs after flow,
cancels the two `a[i].y` and deletes the load, but not the pointer's step. The cancelled loads and differences also leave one
unread frame word each (here 16 bytes), as in `cancelled-term-in-width-macro-leaves-frame-words`.

The source change, and the measured result (`fast_judge.py`, then the app):

| change | score |
| --- | --- |
| `(a[next].y - a[prev].y) / (d * 2)` | 350 |
| both slopes as the sum of two steps, the segment at `prev` first | 181, 165 with the unused frame array 16 bytes smaller |
| and the vertex counter of the next loop kept in `next`, which the loop before has finished with | 0 |

The second change is about allocation order: with one variable in both loops the counter has more references, so it is allocated
before the stepped address of the vertex loop and gets `$a2`.

Failed experiments that would otherwise be repeated:

`p = &a[i];` that nothing reads: 350, no change. A pointer stepped in the `for` header and never read: no change to the two
missing instructions. `a[i].z - a[i].z` and `a[i].z * 0`: folded before the loop pass, 350. The sums with their terms in the other
order 225 to 255, accumulated with `+=` 90 to 145, the counter kept in `prev` 50.

What is controlled evidence and what is one function:

One function. The deletion by flow and the cancelled terms were read in the compiler's dumps. decomp-repair rules:
`neighbour_difference_through_middle_element` and `neighbour_index_counts_next_loop` (each lowers the score alone: 181 and 285).
