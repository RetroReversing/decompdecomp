---
title: The arm written last before a join decides whether the other arms' stores are cross-jumped (SN GCC 2.8.1)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 282-instruction N64 event function, `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. Many
arms of one `if` tree each store a halfword field and jump to a common join; the target keeps a `j join; sh` of its
own in most arms.

The source change, and the measured result before and after (scores, the judge used):

The last link of the chain reads `v`, a halfword field. Scored with the rest of the source exact (app's judge):

- `else if (v != -2) p->f = v; else if (p->g != 0) p->f = -2; else p->f = -1;`: 1600.
- `else if (v != -2) p->f = v; else if (p->g == 0) p->f = -1; else p->f = -2;`: 775.
- `else if (v == -2) { if (p->g != 0) p->f = -2; else p->f = -1; } else p->f = v;`: 0.

jump2 first compares each `j join` with the code just before the join (one matching instruction is enough), so an
arm written last takes over every other arm whose store comes from the same register. Only the plain copy `p->f = v`
stores from a register no other arm uses (`$a0`, the unsigned load), so written last it leaves the others alone.
The existing `branch_polarity` family finds the last step (775 -> 0).

Other steps the same match needed, each found by an existing library family from a source that lacks only that step:

- `p->f = D_word = 0;` kept the word store ahead of the halfword store only with the global declared as an unsized
  array (`D_word[0]`): with a scalar, sched2 moved it after the halfword store (190 -> 0, `unsized_extern_array`).
- A flag local of its own in each arm (90 -> 0, `arm_private_rename`).
- `p->f = cond ? -1 : 0;` in place of a value local set and then stored (850 -> 0; `const_arm_conditional_set`,
  `switch_variable_split`, then `ternary_argument`).

Failed experiments that would otherwise be repeated:

The typed rewrite under the other N64 GCC builds (KMC 2.7.2, SN 2.7.2, gcc 2.8.1) scored above 9000: the profile
was right.

What is controlled evidence and what is one function:

One function. The explanation of jump2 is read from gcc 2.8.1's `jump.c` (`find_cross_jump` with minimum 1 against
the code before the label); that SN's build behaves as that source does is an inference from the scores.
