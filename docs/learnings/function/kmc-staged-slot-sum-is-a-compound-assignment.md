---
title: The last two register rows of a sum into a frame array, `sra $v1, $v1, 12; addu $v0, $v0, $v1`, were `slot += term` and not a term and a sum in locals
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 196-instruction N64 camera state machine (a `switch` on a state word) that adds a matrix row, divided by 4096, to a
three-word frame array. The library alone took the saved best 390 -> 175 (`member_copy_offset_order`) -> 10
(`frame_slot_read_back`). Two register rows were left: ours shifted into a new register and added the term first,
`sra $a0, $v1, 12; addu $v0, $a0, $v0`.

The source change, and the measured result before and after (scores, the judge used):

`a = (x >> 12); t = a + (v[2]); v[2] = t;` as `v[2] += x >> 12;`: 10 -> 0 (the app's judge). `v[2] = v[2] + (x >> 12);`
and `x >>= 12; v[2] += x;` are exact too. decomp-repair rule `staged_term_slot_sum_compound` (#6403).

Failed experiments that would otherwise be repeated:

- None of the 3367 children the library offered at 10 improved on it.
- All three sums as `v[i] += m / 4096;`, with the first one's local left unset: 258. With that local replaced by `v[0]`
  where it is read, 0.

What is controlled evidence and what is one function:

One function. That the term's own local is what takes the new register is a hypothesis: the allocation dumps were not read.
