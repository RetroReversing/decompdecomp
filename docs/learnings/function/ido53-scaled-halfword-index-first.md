---
title: IDO 5.3 puts a shifted halfword index first in a byte pointer sum
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

A 38-instruction state update reads a halfword through an indexed
pointer. It compares that value with the current selection and copies
the selected halfword when they differ. The target loads the unsigned
index, shifts it by one, and uses the shifted index as the first source
operand of `addu`. It then loads through the resulting pointer at a
nonzero displacement.

The application judge scored the saved draft at 270. Correcting a helper
prototype and removing its two extra arguments scored 545. Reading the
table pointer back after assigning it to its global restored 270. A
typed halfword cursor scored 20. Using the cursor for both the comparison
and the true-arm assignment scored 15. The compiler reused the loaded
halfword, so the instruction stream had one indexed load in both versions.

At score 15, the only differences were the index register, the shifted
index register, and the source order of the address addition. Changing
`(u16 *)((u8 *)table + state->index * 2 + displacement)` to
`(u16 *)(state->index * 2 + (u8 *)table + displacement)` gave a linked
match at score 0 with the original instruction count. An index-first
addition in halfword pointer units also matched. Staging the index in a
standalone integer local scored 110, as did staging the scaled offset.

The comparison isolates operand order within one function at a fixed
compiler profile. The target sequence and the single-load behavior
were verified from the linked instructions.
