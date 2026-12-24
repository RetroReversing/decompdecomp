---
title: A flag store before an inlined list search stays its own constant as a one-member record
kind: function
compiler: SN GCC 2.8.1
evidence: verified
date: 2026-12-24
---

A 35-instruction leaf of an N64 game (`sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
-mfp64`): set a mode flag and two sprite fields, then unlink one node from a list if it is in it. The search is
the iterator-class form of
[linked-list-search-iterator-class-inline-contains](linked-list-search-iterator-class-inline-contains.md)
(an empty `struct {} tag` member does what its zero-length array does). The function's recorded profile (KMC
-O1 -g) was wrong.

The source change, and the measured result (the app's judge): the search form scored 615; the flag written
`((struct { __typeof__(G) m; } *) &G)->m = 1;` in place of `G = 1;` scored 0. As a plain scalar store GCC
shares its constant 1 with the search's later `found = 1` and sinks the store (decomp-repair
`global_word_store_before_table_load_member`, third site).

Failed experiments that would otherwise be repeated: `volatile`, `u32` or an array spelling of the flag, a
`u8` or `s16` return for the search, and the store after the search's setup all kept the shared constant
(615-715). `do { G = 1; } while (0);` only reached 355.

What is controlled evidence and what is one function: one function.
