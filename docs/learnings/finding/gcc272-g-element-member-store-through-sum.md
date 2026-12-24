---
title: KMC GCC 2.7.2: (table + k)->m = v forms the element address before the value
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-24
---

A 220-instruction N64 slot reset function, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g`. A nested loop copies one
record's member plus one into another record of the same global array.

`table[k].m = table[i].m + 1;` computes the value first and stores through `%lo(table+off)` with `lui $at; addu $at`.
`(table + k)->m = table[i].m + 1;` forms the element's address first (`addu $v1,$a1,$t0; addiu $v0; sw $v0,0x20($v1)`)
and the base is hoisted out of the loop: 720 -> 0 (judge: fast_judge). A block-local `Slot *p = &table[k];` was also 0.

The other steps were library families already: `call_chain_swap` (order of a chained float assignment from a call) and
`frame_gap_scaffold` (an unused `f32[2]` below the address-taken floats; scaffolding). decomp-repair rule
`global_element_member_store_arrow` (#5356). One function; not shown to be a general rule.
