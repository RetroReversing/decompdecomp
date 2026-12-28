---
title: Register rows across a join from staged addresses go away as typed members, with the biased index in a local
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

What the function looked like: 63 Thumb instructions, `agbcc -mthumb-interwork -O2`. An index picks either a member array of
the record behind a pointer global or, above 3, an element of a record array it points at (`subs r2, r5, #4; ldr r4, =G;
ldr r1, [r4]; adds r1, #0xc8; ldr r0, [r1]; lsls r2, r2, #6; adds r0, r2, r0; strh r3, [r0, #0x34]`), twice: once to clear
fields, once after the join to set a flag bit. The saved best (220) had every instruction right, 32 register rows and two in
another order: each address step was a statement on a function-wide byte pointer or offset local.

The source change, and the result (the app's judge): written from the listing with one record type, `G->recs[i].flag |= 0x8000;`,
`G->arr[n] = 0;` and so on, it scored 1055 at the first compile. The only wrong code was the pair of stores with
`recs[n - 4]` written twice: agbcc moved the bias behind the shift (`lsls r1, r6, #6; ... ldr r4, =0xFFFFFF00`, one more saved
register). The target's `subs` before the shift says the index was a local there, `s32 index = n - 4;`: 0. The single access
after the join keeps `recs[n - 4]` in the expression, and its target has the `0xFFFFFF00` from the pool. So `subs #K` before
the `lsls` is an index local, and `ldr =-(K * size)` after it is the bias written in the subscript.

What each part gives alone, from the saved best: the pair of stores as members 145, the member array's element after the join
420 (worse), the record's word 205; all three 0. decomp-repair's `thumb_staged_global_pair_store_as_members` (#7831) offers
them as one child, 220 -> 0.

What was tried and failed: `prove_chain.py --families all` from the saved best stopped at 65 (its cap of 400 judged
variants); `old_agbcc` and `-fprologue-bugfix` give the first typed rewrite the same 1055.

What is controlled evidence and what is one function: the parts were measured by undoing them one by one; the reading of
`subs` against the pooled bias is from this function's two sites.
