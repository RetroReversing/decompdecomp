---
title: A set-up function's frame record is filled by whole sub-records, its pointers before the address run
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 136-instruction N64 function that fills a 0x58-byte frame record and passes it. The saved best (245, register rows everywhere) had the
words staged in locals, a 64-bit copy, three fences and an `if (0)` loop. Written from the target with typed records (three `Vec3`
assignments, then the pointers, then eight symbol addresses) it was 0 at the first compile (the app's judge).

From the best, scores with one change more each time: fences opened 797; the copies as three-word record assignments 125; the pointer stores
above the address run 120; the loop scaffolding dropped 20; two pointer stores swapped 0. With the fences kept the copies change nothing
(245), which is why a search from the best stalls.

Controlled: decomp-repair `frame_triple_staged_or_split_record_copy` and `local_stores_above_address_run` (#6593), then the older
`explicit_loop_backedge` and `independent_statement_swap`, make 797 -> 0.
