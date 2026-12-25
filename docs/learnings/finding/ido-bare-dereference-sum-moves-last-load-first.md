---
title: A sum's bare dereference is loaded first; a member read keeps the written order
kind: finding
compiler: IDO 5.3 -O2
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:
Two sums such as `p->a * 0x3E8 + *q + *r`, where one `lw` and its `addu` were out of place. IDO 5.3 with four-case jump tables, `-O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.

The source change, and the measured result before and after (scores, the judge used):
Each dereference written as a one-member record read, `((One *) q)->v`, terms in the target's order: 343 -> 0 with the rule's one child, one sum alone 47 (app judge). decomp-repair rule `dereference_sum_member_reads`.

Failed experiments that would otherwise be repeated:
Reordering bare dereferences did not help; accumulator locals scored far worse; rewriting sums made only of dereferences as well scored 1085.

What is controlled evidence and what is one function:
One function.
