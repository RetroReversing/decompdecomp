---
title: a word-at-a-time string length returns through one shared subtraction from a lowered base
kind: function
compiler: gcc-2.7.2-kmc
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 33-instruction N64 leaf: a byte loop to word alignment, then a word test per byte lane. Every return `j`s to one
`jr $ra`, no branch-likely. Exact under gcc-2.7.2-kmc `-G0 -mips3 -mgp32 -mfp32 -O2` (also sn-n64-272 `-G0 -mips3
-O2`); the project default, SN GCC 2.8.1, never came closer than 650.

The source change, and the measured result before and after (scores, the judge used):

The three partial-word returns set a base (`base = start - 1;` and so on) inside their `if` and `goto sub;`, where
`sub: return s - base;`; the alignment and first-lane returns are plain `return s - start;`. The last lane must be
`if (!(c & 0xFF)) { base = start - 3; goto sub; } s += 4; goto loop;`: with the base set before an
`if (c & 0xFF) { ...loop }` the score stays at 35. From m2c's draft the library's chain (goto_shared_tail,
branch_polarity, assignment_at_use, paired_integer_lifetimes) reaches 35 by itself, and rule
`goto_arm_return_tail_swap` closes it (35 -> 0). Judged by the app's judge.

Failed experiments that would otherwise be repeated:

`return s - (start - 1);` in each arm (515 under KMC): GCC reassociates it. Writing the word loop as `for (;;)`
(615) or `while (c & 0xFF000000)` (2860): the `lui` constants are hoisted or the loop is rotated; the target's
loop is a label and `goto`.

What is controlled evidence and what is one function:

One function. The scores above are controlled recompiles of it.
