---
title: A goto search with a stepped cursor is a counted loop over a record row, and an unused long long sizes the frame (819 -> 0)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-24
---

A 71-instruction N64 function (SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`): a loop
whose bound is a member plus a virtual count, which searches a record table for each index (the inner exit test stays
at the top, `slt; beqz; nop`, and the loop jumps back with `j`) and lays out one row of another table.

The source change, measured with the app's judge (saved best 819):

- Exact typed source: `while (1) { if (i >= count) break; if (recs[i].num - 1 == index) { found = 1; break; } i++; }`
  over a record type, the count read from its global, and the bound written as an `inline` helper that takes the first
  member as an argument (so the member is read before the virtual call): 0.
- From the saved best: the `goto` loop with a `u32` cursor becomes that `while (1)` over
  `((struct { u8 a[S]; } *) &B)[i].a[K]`, with `found -= 1;` as `found = 0;` (819 -> 14, rule
  `goto_counted_cursor_search_record_loop`, RetroReversing/decomp-repair#5452); then the unused
  `long long phantom_wide` goes, which was 8 bytes of frame (14 -> 0, family `phantom_wide_drop`).

Failed experiments that would otherwise be repeated:

A `for` loop over the records scores 2028 (the test is rotated) and an inline search helper 2083. The loop edit alone
with a byte sum (`B + i * S + K`) stays at 450-464 (the offset folds into the address), and so do
`((u8 (*)[S]) B)[i][K]` and `*(u8 *) &row[i].a[K]`: only the direct member read keeps the offset in the load.

What is controlled evidence and what is one function:

One function.
