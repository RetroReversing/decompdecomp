---
title: An append index zeroed in its declaration keeps the store cursor's shift (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 159-instruction function that counts the live records of a table, allocates a pointer list, fills it (`list[k++] =
rec`), sorts it and writes one text line per entry. The target builds the store cursor before the fill loop as
`move $v0, $s1; sll $v0, $v0, 2; addu $v1, $v0, $s3`; ours started it at the list (`move $v1, $s4`) and ran one
register round from there.

Source changes, from a plain typed rewrite (not from the m2c draft), judged by the app's judge:

- the plain rewrite: 590;
- the record count read as a one-element array (`extern u32 n[];`, `n[0]`), so the fill loop loads it again after each
  pointer store: 305 (library `reread_scalar_record` makes this step);
- `s32 k = 0;` in the declaration instead of `k = 0;` near the fill loop: 0 (decomp-repair rule
  `counted_index_zeroed_in_declaration`).

A `k = 0;` as the function's second statement is exact too. Set just before the loop, `k = i`, `k = 0` in the `for`
header, or a zero set inside the guard all stayed at 305. The reading that the compiler folds a zero it can see inside
the block, and not one set past the first loop, is a hypothesis: the compiler's passes were not read.
`do { } while (0)` around the calls or the initialisers made it worse (730 to 1100).
