---
title: A row of a table behind a pointer global: index first when subscripted, base first through a pointer local
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 49-instruction N64 lookup that fills a table row on first use and returns a halfword through it. The saved best was 135
for a long time, with only the operand order of `addu` left and the global's load scheduled too early: the target has
`addu $a0, $s1, $a0` (scaled index first) for three rows and `addu $v0, $v0, $s1` (base first) for the last.

Source change, with the table as `extern Rec *G;`:
- `G[i].m0` at every row gives the index first, and the load in the target's place (135 -> 5). A search's view,
  `((struct Rows *)G)->e[i].m0` on an `s32` global, gives the base first. `*(Rec *)(i * 12 + G)` on the word is the same as `G[i]`.
- the last row, tested and then returned from, is held in a local: `r = &G[i]; if (((u16 *)r->m0)[1] & 1) return
  *(u16 *)r->m0;` (5 -> 0). `r = G + i;` and `r = G; r += i;` are 0 too.

No help for the last row: the base in a local (`r = G; r[i].m0`), a `?:` return, and every other spelling of the sum (all 5).

Controlled: from the saved best decomp-repair `row_view_symbol_scaled_index_first` (it did not read a lower-case stride
before) gives 5 and `row_view_symbol_base_first_tested_return` 0, in the isolated judge.
