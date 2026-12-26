---
title: A sound-channel picker: two for walks sharing a call whose middle arguments m2c lost
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 72-instruction N64 sound-channel picker, saved best 2205 (m2c's draft). Written like its matched neighbour (a typed channel record, `for`
loops, `goto out` after a hit) it was 280 at the first compile, and 0 with the last parameter copied into a local where the target loads it
(`pri = arg5; if (pri == -1) ..`): as a parameter changed in place it is loaded in the first block.

The draft was another program: the callee takes five arguments and the draft passed two (the caller's own $a1-$a3 go on untouched), and the
best record's pointer was never set. From the draft: arguments alone 3069, with the pointer 2464, the two `for` loops with one counter and
`else { r = 0; }` 0. decomp-repair `m2c_goto_search_then_best_scan_shared_call_for` 2205 -> 1049, then
`m2c_call_lost_parameters_before_stack_argument` 0 (#6709).
