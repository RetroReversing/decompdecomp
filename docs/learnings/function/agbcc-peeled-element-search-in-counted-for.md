---
title: A peeled search over earlier elements is a plain for loop inside a start/count for (agbcc)
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-29
---

What the function looked like: a 150-instruction GBA Thumb list spawner (agbcc, `-mthumb-interwork -O2`; old_agbcc gives
the same bytes). For each new object it looks for an earlier one with the same definition, then sets up or copies it.
m2c drafted the inner loop as `if (j < i) { if (*first != key) { do { .. break; } while (..); } }` with `first`, the
address of the first element, set outside the outer loop, and held the stride `0xB4` in a local (saved best 2830).

The source change and the measured result (isolated app judge, then accepted by the app): element records of 0xB4 and
0x1C bytes, `u16` parameters, `for (i = start; i < start + count; i++)` and inside it `for (j = start; j < i; j++) { if
(a[j].def == b[i].def) { break; } }`, every field as `a[i].m` at its use, no locals but the two counters. Exact at the
first compile. The hoisted pointer, the `muls` by a kept 0xB4 and the peeled first test are all the compiler's own.

From the saved best the library now gets there too: `typed_draft` 1431, `loop_invariant_key_copy` 993, decomp-repair
`thumb_peeled_element_search_for` 590, `cast_only_param_narrow` 263, `thumb_start_count_parameters_counted_for` 0
(PR 7925), with the families named in that order.

Failed: the outer `for` alone while the peeled search stands (993 -> 3430); narrow parameters alone (991). Earlier
agents' edits to the stride local, one at a time, all stayed at 2830 or above.

What is controlled evidence and what is one function: the edits were judged in every combination; one function.
