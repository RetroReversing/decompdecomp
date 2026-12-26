---
title: KMC GCC menu loop written inside the search that finds its record
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

A 560-instruction N64 menu: find a 0x40-byte record by its id, then run the menu until a button is pressed. The target
makes the table's address and a constant 1 before the search although only the code after it reads them. loop.c moves
invariants out of the loop that holds them, so that code is inside the search: `for (i = 0;; i++) { if (T[i].id == key) {
...the whole menu...; break; } }`. The counter `i` is the one later loops use again, so it is not removable as an induction
variable, the record's address gets no stepped register, and flow deletes the counter.

Judged: saved best 19134; typed records 7163; `u32` disabled bits (a signed word lets GCC fold `(x >> i) & 1`) and the
rectangle declared in the draw block 4440; the colours set apart 3678, with the search as a loop of its own. The menu moved
inside the search 5378 (6138 with a counter used nowhere else), then the scan's start merged into the option count 35, and
the alpha merged into the text width 0.

The move into the loop is worse by itself, and the same merges without it stop at 3433: a greedy chain never finds this
one. decomp-repair: `record_search_found_work_inside_loop`, then `disjoint_local_merge` twice (use `prove_chain.py
--in-order`). One function, no controlled test.
