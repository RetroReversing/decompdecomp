---
title: A found-store search loop with no flag or counter test is a goto past the store (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -O2 -g
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
a 217-instruction N64 frustum culler, `-G0 -mips3 -mgp32 -mfp32 -O2 -g`. Two searches over a list test each entry
against two planes (`c.lt.s; bc1tl` straight to the outer step) and store the index after the inner loop, with no
flag and no test of the inner counter.

The source change, and the measured result before and after (scores, the judge used):
`if (test) goto miss;` inside the inner loop and `found = i; miss:;` after it. App judge: a `for` with `break` and
`if (k == 1) found = i;` 830, an inlined predicate 1560, the goto form 50; a counter of its own for the first
(matrix) loop, whose counter the searches reused, then 0. The rewrite is decomp-repair rule
`search_miss_goto_past_found`. The matrix loop needs `src = TABLE; src[i].x` through pointer locals (the library's
`loop_table_local` does part of that).

Failed experiments that would otherwise be repeated:
a `static inline` predicate returning 0 or 1 leaves a flag register and a second branch in every spelling tried.

What is controlled evidence and what is one function: one function.
