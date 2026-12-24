---
title: KMC display-list builder with a translation matrix: array global, typed pool, chain head sunk
kind: function
compiler: gcc-2.7.2-kmc
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 145-instruction N64 display-list builder (eleven commands and a float translation matrix passed to guMtxF2L),
gcc-2.7.2-kmc `-G0 -mips3 -mgp32 -mfp32 -O2 -g`. The m2c draft scored 9544.

The source change, and the measured result before and after (scores, the judge used):

A plain typed rewrite (`gCmd(gSubDlCursor++, w0, w1)`, the matrix as chains of 1.0f and 0.0f) after a matched
neighbour's C scored 4214 with `-g`. Then, with the app's judge:
- a u16 global read for a command word spelled `*D` with `extern u16 D[];` (4214 -> 2995 alone; 1795 if only
  this is left out of the match). Library: `unsized_extern_array`;
- the matrix pool as a record pointer, `&pool->m[i + 38]`, not integer address sums (`address_global_pointer`);
- the translation stores between the 1.0f chain and the 0.0f chain (`independent_statement_swap`, three times);
- the chain's outermost target `m[3][3] = 1.0f;` written after the translation stores (20 -> 0). New rule
  `literal_chain_head_sink` (decomp-repair #5391).

Failed experiments that would otherwise be repeated:

A static inline translate helper (6075), float locals for the three translation values (8470), and matrix
element stores written one per element in row or column order (5500 to 7690).

What is controlled evidence and what is one function:

One function.
