---
title: A scaled offset local over a byte pointer global is a record subscript written at every access
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 40-instruction N64 resource loader, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2` (the profile unchanged). It stores a
call's result in a 12-byte row of a table behind a pointer global, and loads the row's first word when it is zero. Saved
best 390: `extern u8 *D; s32 offset = arg0 * 12; *(s32 *)(D + offset + 4) = value; ..`. The target has the scaled index
first in each sum (`addu $a0, $s1, $a0`), loads the pointer before it scales the index, and stores one call's result in
the next call's delay slot; ours had the pointer first and the store early.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge`, then the app's verdict (0): `D[arg0].m4 = f(); if (D[arg0].m0 == 0) { D[arg0].m0 = g(..); h(D[arg0].m0, ..); }`
with a three-word record: 390 -> 0, the shape of two matched neighbours. cse shares the scaled index across the calls by
itself. The global may stay `u8 *` with the cast at each use (0), and the first call's result may stay in a local (0).

`prove_chain --families all` from the saved best: `single_use_inline` 240, `member_array_rows` 75, then nothing.
decomp-repair rule `scaled_offset_local_word_row_index` does it in one child: 390 -> 0.

Failed experiments that would otherwise be repeated:

The rows as a pointer to an array, `extern s32 (*D)[3];` with `D[arg0][1]`: 180. The row has to be a record.

What is controlled evidence and what is one function:

One function; the spellings are controlled on it.
