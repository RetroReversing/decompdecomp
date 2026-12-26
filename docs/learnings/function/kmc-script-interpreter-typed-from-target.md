---
title: A 1,812-instruction script interpreter written typed from the target, and the load/store order steps that closed it (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

An N64 cut-scene script interpreter, 1,812 instructions, `-G0 -mips3 -mgp32 -mfp32 -O2`: a loop round a jump table of 39
commands (`do { switch (*data->script) { .. } } while (done == 0);`), each arm reading its own command record at
`data->script`. The saved best was a stub (181005).

The source change, and the measured result before and after (scores, the judge used):

Written from the target with one record type per command: 16435 at the first compile, then 14845, 3225, 2550, 1380, 1000, 0
(fast_judge; the first, the 1000 and the 0 also through the app, which recorded the match). Each step below was then undone alone in
the exact source, so the score is what that one spelling is worth:

- A local holding the fade level that is tested, subtracted and shifted, for reads of the field or global each time: 8975.
- `G = name;` as the first statement of the block, not just before the call where its `sw` is: 2425. The target reads
  `p->a` again (`lw $v0, 0x18($s2)`) though the condition had just loaded it; an earlier store makes cse forget it.
- The first halfword of a rectangle read into a local before the others and stored fifth: 1870.
- `s8 *name;` declared in each block, not once for the function: 1190.
- A matrix pointer global passed to a call after stores to a vector, read as a record's member: 1000. As a plain
  `extern T *G;` its `lw $a0` was scheduled above the stores and the registers after it moved.
- The lookup's result put back into the `name` local that was its argument: 915.
- The rectangle as `s16 *r` with `r[0]`, not `r->x0`: 650. Only the first element matters.
- One `s32` local for both halfwords converted to float: 360.
- `p->end = q->n - 1; if (c) { p->end -= 2; }`, not `= q->n - 3`: 215.

Rules (decomp-repair #6721), each making the exact source from the C with that step undone:
`scalar_store_before_call_to_run_head`, `global_pointer_argument_after_stores`,
`record_first_halfword_plain_read_before_global_stores`, `last_index_stepped_again_in_guard`.

Failed experiments that would otherwise be repeated:

- For the last 1000: the block's `G = name;` at seven other positions (1240 to 2340), its index through a local (no change),
  and the index or the name table as record members (1625 to 3545). Only the pointer the call takes was wrong.
- A global byte store typed as a record member and a local for the curve's direction had looked necessary on the way;
  undone in the exact source both still give 0.

What is controlled evidence and what is one function:

One function. The scores of the undone steps are measured; the reasons (cse forgetting loads after a store, sched's
`true_dependence` letting a struct member's reference pass a scalar global's) are from knowledge of GCC 2.7.2 and were not
checked in a dump here.
