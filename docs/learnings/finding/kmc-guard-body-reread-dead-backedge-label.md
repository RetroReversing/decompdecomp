---
title: A guarded block that reads and tests its guard's count again needs a two-use label at the block start
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 463-instruction N64 per-cell update, KMC GCC 2.7.2 `-O2 -g`. Its first loop ends with `if (a >= 2 || b >= 2) { if (a
>= 2) for (j = 0; j < a; j++) {} if (b >= 2) ... }`. The target loads `a` again inside the block and holds the guard's
`sltiu` in `$v1`; every plain spelling let cse reuse the guard's compare (and jump threading added a `j`), 620.

The source change, and the measured result before and after (scores, the judge used):

`f = a < 2; if (!f || b >= 2) { show: if (f) { st->x = 0.0f; } /* repeats the store before the guard */ ...loops...
do { k = 0; } while (0); if (k) goto show; }`. 0 (app judge). The dead back edge alone, under the plain guard, scores 10
(`$v0` for `$v1`); the flag without it stays 220. Both are scaffolding; the program is unchanged.

Failed experiments that would otherwise be repeated:

Flag, ternary, statement-expression, static inline and do-while spellings of the guard (220-955); inner counts through
a second pointer or `base[i]` (the address leaves `$s1`); volatile reads (not faithful, and the address changes);
`-fno-thread-jumps`, `-fno-cse-skip-blocks`, `-fno-rerun-cse-after-loop` (each breaks other rows).

What is controlled evidence and what is one function:

One function; the mechanism (cse's skip-blocks needs a one-use label, as in `cse2-dead-backedge-label`) is inferred
from that finding and the measurements, not read from dumps here.
