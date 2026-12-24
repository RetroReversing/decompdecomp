---
title: A fixed-table setup's cursor fill loops are indexed for loops (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 127-instruction N64 routine that fills a 288-word table in four runs (8, 9, 7, 8, the fixed Huffman code lengths of
inflate), builds two tables with a seven-argument callee and calls a decoder. Its address range was set to KMC GCC
2.7.2, under which it stayed at 3160. The project's default SN profile above builds it exactly.

The source change, and the measured result before and after (scores, the judge used):

The published shape of gzip's `inflate_fixed`, written plainly with one counter `i` that also takes both callee
results, was 0 at its first compile (saved best 3160 under KMC, 3735 under SN):
`for (i = 0; i < 144; i++) l[i] = 8; for (; i < 256; i++) l[i] = 9; ...` with no pointer local, no cursor and no
`volatile`. The compiler makes the cursors and the countdown of the first loop by itself.

From the saved best's cursor loops, under SN: writing only the five loops as indexed `for` loops took 3645 to 495,
and reading the two globals directly, reusing the counter for the second callee result and dropping `volatile`
finished it. From the saved best's plain form the library now reaches 0: the JSON rule
`counted_word_fill_cursor_to_indexed_for` (decomp-repair #5372, 3645 -> 800), then `symbol_arg_local_inline` (425),
`word_flag_store_and_member_flags` (105) and `disjoint_local_merge` (0). A greedy chain over all families stops at 100
because `scalar_storage_reuse` takes the local that `disjoint_local_merge` needs.

Failed experiments that would otherwise be repeated:

`-fno-strength-reduce` (the kept closer attempt, 1600) is wrong: the target's cursors are strength-reduced givs.
Keeping `volatile` on the two table pointers costs 320.

What is controlled evidence and what is one function:

One function. The loop result and each reverted edit were measured with the app's judge in isolation.
