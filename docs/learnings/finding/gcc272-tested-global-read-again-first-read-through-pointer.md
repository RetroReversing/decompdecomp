---
title: A global tested and loaded again: the first read goes through a pointer
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

The target loads a global, compares it, and loads it again in the branch's fall-through (`lhu $v0; sltiu; bnez; nop; lui; lhu $v0`), and ours
keeps one load in `$v1`. By name, cse gives both reads one register. With the first read through a pointer local, `u16 *p = &G;
if (*p < 4 || in_range() || in_state())`, both loads stay, and the address still ends as `%lo(G)`.

**Controlled:** an N64 camera reset, 46 instructions, everything else equal: by name 320, through the pointer 0. Declaring the global
`volatile` instead also splits reads the target shares (390), so a draft that has it should lose it first. The two later terms are
`static inline u8` predicates (`masked_flag_guard_chain_u8_inline_predicates` writes them, 1550 -> 320); matched neighbours have the same guard.

**Failed:** the first test in an inline of its own (`s8` 300, `u8`, `s32`, `u32` 320 or worse), an early `return`, `else if`
with the body repeated, a `goto`, `*(u16 *)&G` without a local.

**Repair:** decomp-repair #6663, `tested_global_first_read_through_pointer`.
