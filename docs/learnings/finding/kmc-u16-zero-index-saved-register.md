---
title: A saved register set to zero and never read is a u16 index local (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-24
---

An N64 HUD entry drawer (316 instructions, KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2 -g). The target saves `$s1`, sets it
with `addu $s1, $zero, $zero` in the first branch's delay slot and never reads it.

The source: `u16 index; index = 0;` with one array member subscripted `p->sprites[index]` in every arm. Judged by the app:
plain literal subscripts 336; the `u16` (or `u8`) index 0; an `s32` or `u32` index 1000 (`sll; addu` stays after the
joins); `s16` 531 (the frame grows to 0x58).

Failed: indexing only one single-read member (same 336); indexing every member, which changes which call arms merge
(2760). The draft also needed the callee's matched prototype (constants as floats) and each call written in its own
switch case and if arm, leaving GCC to cross-jump them.

One function; the decomp-repair rule `zeroed_last_member_subscript_narrow` offers the index.
