---
title: Display-list strip drawer whose two loops test at the top (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 302-instruction N64 text batch drawer: an outer loop over image columns and an inner loop over glyph records, each
glyph a texture rectangle. Both loops test at the top (`slt; beqz out`) and jump back with `j`, yet the cursor and the
record offset are strength-reduced, so they are real loops, not `goto`s. The column-width sum loop between them is
rotated as usual.

The source change, and the measured result (app judge): one typed rewrite with `gfx++` packet macros scored 4230.

- Each loop written `for (;; i++) { { s32 n = p->count; if (i >= n) break; } .. }`: 4230 -> 130. A block with a
  declaration emits `NOTE_INSN_BLOCK_BEG`, where `expand_end_loop` (stmt.c) stops looking for the exit test. A
  `({ i < n; })` loop condition gives the same code. decomp-repair `for_loop_test_at_top`, applied twice, reaches the
  same score from the plain `for` loops.
- The texture rectangle's right and bottom edges in locals declared before the packet (`x1 = x + w - 1; y1 = y + h -
  1;`): both sums are then computed before the first shift (120 -> 0 as the last step; decomp-repair
  `shifted_edge_sum_pair_locals`).
- The load-tile word grouped as `(0x07000000 | lrs) | lrt`, the usual macro order (10 -> 0; family `reassociate`).

Failed: KMC gcc 2.7.2 (8625) and the SN 2.7.2 profiles (4390 to 8924) on the plain rewrite. The kept m2c draft (`goto`
loops, `M2C_FIELD`) stood at 1210 after 66 attempts.

One function's evidence; the reason for the loop shape is read from the compiler's source, not traced in a dump.
