---
title: A table header's count read again by the loop needs the header typed as a record (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

A leaf that relocates a mesh header's offsets and converts each record's words to floats in one loop (126 instructions,
an N64 game). The target reads the count again at the loop's end (`lw $v0, 0($a2); sltu; bnez`) and copies the base
address into a register of its own before the loop (`move $t0, $a2`); the saved best kept `count = hdr[0]` in a local.

The source changes, from the saved best scoring 275 (app's judge, standalone):

- the loop's bound read again, `i < hdr[0]`, on the `s32 *hdr` cursor: 1535 alone (the set-up block is scheduled differently);
- `hdr` as a record's pointer with the bound still in its local: 275, unchanged;
- both: 0. The `void *` parameter and the typed local copied from it give the `move $t0, $a2`: with one typed parameter
  and no copy, a full typed rewrite has that row and the counter's register wrong.

Why, read in the dumps of both forms: `hdr[k]` is an address sum, which GCC 2.7.2 marks as part of an aggregate (`mem/s`),
and `hdr[0]` a plain dereference (`mem`). That mark on the count's load is the only difference in the code before the first
scheduler. Between the set-up and the loop the function stores the table's pointer to a scalar global, and sched.c's
`true_dependence` lets a load at a varying address pass a store to a scalar at a fixed address only when the load is marked:
the member's load moves above that store, the plain one gets a dependence on it and waits. (An earlier version of this entry
guessed the reverse, the plain load passing the member stores.)

decomp-repair rule `word_header_cached_bound_reread_in_record` offers both as one child (275 -> 0).
One function; the scores of the single edits are controlled.
