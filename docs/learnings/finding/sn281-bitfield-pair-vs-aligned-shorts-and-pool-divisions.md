---
title: SN GCC 2.8.1, a word pair as aligned s16 members, and shared pool constants in divisions
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: observation
date: 2026-12-29
---

Case 1, a 187-instruction screen-adjust routine (`-mfp64`). A four-byte `{start, end}` pair held in a register, built,
clamped against its original and stored back. As `s32 start : 16; s32 end : 16;` the clamp compare sign-extends one side
into a register the store then uses (one extra `sra`, score 105). As `struct { s16 start; s16 end; }` with
`__attribute__((aligned(4)))` the compare shifts in place and the copy is an `andi`: 105 -> 0. Rule
`int_bitfield_halves_as_aligned_shorts` (decomp-repair #8308). The same routine also needed `s16` locals for one
entry's two ends (the divisor is taken from the registers, not re-read), the division written in both arms of the
`if` (the dividend's shift then sits in each arm), and a statement-order search (move one statement at a time, only
orders that keep every read after its write).

Case 2, a 185-instruction float routine (`-mfp32`). A value read into locals, then stored into a two-float frame
record after both reciprocals, with `sx = *(f32 *) K / px; sy = *(f32 *) K / py; len = *(f32 *) K;` (the constant
written in the divisions, the variable set after them) gives the target's load order: 140 -> 0. The library already
reaches this from the typed form (`float_steps_own_locals`).

Failed: a `u8`/`short` base type for the bit-fields (6073); unioning only the hStart pair; spelling the clamp as a
ternary, a subtraction test or a cast (105-615).

One function each; the compiler reason is a hypothesis (SN GCC 2.8.1 has no public source).
