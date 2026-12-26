---
title: The constant of a step or a returned difference stays in its own sum only behind a statement or a narrowing cast
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

A small constant added with other terms does not stay where the C puts it. KMC GCC 2.7.2 `-O2` regroups one integer
expression, so the constant ends beside the register variable, unless a statement or a narrowing cast separates them. The
target's order of `addiu` tells which the source had. Three cases, in two neighbouring matched functions:

| target | C that gives it | C that doesn't |
|---|---|---|
| `addu $v0, $v0, $v1; addiu $v0, $v0, 1; addu $t3, $t3, $v0` | `{ s32 n = p->a + p->b + 1; y += n; }`, or a `static inline` returning the sum | `y += p->a + p->b + 1;` (three sites, 860) |
| `addiu $v1, $t3, 1; addu $v0, $v0, $v1` and so on, y stepped first | `y += p->a + p->b + 1;` | the sum in a local (675) |
| `addiu $v1, $s2, -1; subu $v0, $v0, $v1; sll 16; sra 16` | `return (s16) (sum - (s16) (y - 1));` | `return (s16) (sum - (y - 1));` (`addiu $v0, $v0, 1; subu`, 155) |

Parentheses change nothing (`y += (p->a + p->b + 1);`: still 860, and still 0 where the plain statement is right). The narrowing cast leaves no instruction of its own, because the result is narrowed anyway. Only the
cast in place does it: the step in an `s16` local scores 450, in an `s32` local 650, with no cast 155.

The first and second row are the same line of source in two functions of one file, so read each site; don't carry the choice over from a
sibling. That one has a helper and the other the plain statement is what the bytes need, not proof of what the game's source looked like.

Each case is one edit on a finished source, undone and restored (isolated judge). The regrouping is inferred from the output; no pass dump was read.
decomp-repair's `compound_two_reads_and_constant_as_own_sum` and `return_difference_stepped_halfword_kept` (#7119) write the first and third, each guarded by the listing.
