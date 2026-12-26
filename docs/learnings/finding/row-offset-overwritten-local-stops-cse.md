---
title: A row offset scaled in place is recomputed at every access; a halfword copy of the index gives it one more reference
kind: finding
compiler: KMC GCC 2.7.2 (gcc-2.7.2-kmc) -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function looked like: a 168-instruction N64 menu routine that tests and sets a flag in
`table[G].rows[i].flags` seven times, `G` a global byte. The target keeps `G` and `i * 20` in registers between
accesses, but computes `G * 20` (`sll; addu; sll`) and loads `rows` again at each one.

Why: cse.c finds the earlier product and load in its table however the subscript is cast, so the plain form shares
them. A variable that is set again has its entries invalidated, so an offset held in one block-local and scaled in
place (`{ s16 o = G; o *= 20; ... }`) is computed again at every access. An `s32` offset still shares some.

Measured (fast_judge; the last also by the app's compile_and_diff): plain typed records 7020; the offset scaled in
place at each access whose subscript adds no constant, with the row pointer in a local for the stores, 115. What was
left were two pairs of registers swapped by priority in global.c (references against length). Building the offset as
`u16 g = G; s16 o = g * 4; o += G; o <<= 2;` compiles to the same three instructions, but reads `G` through a halfword
and a word extension that combine folds afterwards, and global.c still counts both. At one access of each pair: 55, then 0.

Tried and worse: `o *= 4` for the last step, or one expression, turns the operands of the `addu` round (10); `o` as
`s32` 455; the halfword copy at every access 2785; bit-fields 9805; `-fno-cse-follow-jumps` does not stop the sharing.

Library rules: `table_row_offset_local_scaled_in_place` and `scaled_row_offset_halfword_copy`.
