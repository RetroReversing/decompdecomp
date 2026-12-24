---
title: A table of index pairs read flat gives two stepped pointers (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-24
---

A 153-instruction collision routine walks a table of 12 index pairs (edges of a box) and the target steps two
pointers, one at the table and one a word on. gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g.

`T[i][0]` / `T[i][1]` on `s32 T[12][2]` computes each address; `T[i * 2]` / `T[i * 2 + 1]` on the flat table gives
the two pointers: 3137 -> 840 (app's judge). With it, a row pointer for the parameter's matrix member
(`f32 (*mtx)[3] = body->mtx;`) and the repair library's store-order families reach 0; without the row pointer they
stall at 765, with `T[i][x]` at 1886. The rules are `pair_table_flat_subscript` and `param_matrix_rows_local`.

One function; the flags are the profile it matched under (`-g` as its matched neighbours).
