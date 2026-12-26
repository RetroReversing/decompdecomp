---
title: A global stored after a pointer member's reload is a record member, its neighbours read plain scalars (SN GCC 2.7.2)
kind: finding
compiler: SN GCC 2.7.2 sn-n64-272-0006 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A set-up function of an N64 puzzle game, 620 instructions, had stopped at 290 with one block out of order. After a call's
result the target runs `lw p; sh $zero, 0x14(p); lhu T1; sw $v0, G1; lw p; lhu T2; sh 0x16(p); sh G2`, then `jal` with a
stack argument's `sw` in its delay slot. Ours reloaded the pointer (`lw`) above the `sw $v0`, and the `sh` to `G2` took the
delay slot. The source is the plain one, in natural order:

    G1 = f(...);
    o->p->x14 = 0;
    o->p->x16 = T1;
    G2.y = T2;

What decided it was the declarations, not the statements: `T1` and `T2` are scalars (not `extern u16 T1[];` read at `[0]`)
and `G2` is a record's member (not `extern u16 G2;`). Judged with `fast_judge.py`, the match confirmed by the app:

| `T1`, `T2` | `G2` | Score |
| --- | --- | --- |
| `[]`, read at `[0]` | scalar | 390 |
| scalars | scalar | 900 |
| `[]`, read at `[0]` | one-member record | 390 |
| scalars | one-member record | 0 |

Why (read in `sched.c`, `true_dependence` and its siblings, not traced further): a member access at a varying address conflicts
with an array element or a record member at a fixed one, and not with a scalar. So each global's type adds or removes edges
between it and the member stores around it, and the priorities of the whole block follow.

What did not help: every order of the four statements, a local for either value, `G1` as a record or an array (it is a
scalar; 440 at best with the original declarations), and inline setters. A grid over the *types* of all the globals in the
block together with the statement orders (1008 candidates, two and a half minutes) found it at once.

Two matched functions of the same game with this block were matched with the array spelling and a scalar `G2`. One of them,
judged with the types above, is exact too: a matched neighbour's declarations are not proof of the original types.

A temporary for a value the statement reads directly (`y = T1; ... = y;`) left 15.

Rule: decomp-repair `member_store_pair_scalar_reads_record_global` (from 390, and from the searched 290, to 0).
