---
title: libultra reverb.c (alFxNew, alFxParamHdl) under SN GCC 2.8.1 with -mno-split-addresses
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mno-split-addresses
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

libultra `reverb.c`: `alFxParamHdl` (121 instructions, a `switch` on `(paramID - 2) % 8`) and `alFxNew` (257
instructions, a `switch` on `c->fxType`). Each jump table is read as `lui $at; addu $at,$at,idx; lw lo($at)` and the
double constants as `ldc1`.

The source change, and the measured result before and after (scores, the judge used):

Both written from the published source with float literals (`(f32)v * 0.001f * 2.0 / outputRate` and
`(f32)v * ((output - input) * 5.776226504666198e-06)`), judged by the app's judge: `alFxNew` 10637 to 0 at the first
compile. `alFxParamHdl` (10505) was 0 once `FFCOEF`'s case stood before `FBCOEF`'s and `s32 p` before `s32 s`.

Failed experiments that would otherwise be repeated:

`gcc-2.8.1-pm-sn-as` gives the `$at` table form but splits each double into two `lwc1` (best 1675). `sn-n64-281`
without `-mno-split-addresses` builds the table's address in a register (2160). The division written
`(f32)v / 173123.404906676` scores 2265 under `gcc-2.8.1-pm-sn-as` without `-ffast-math`.

What is controlled evidence and what is one function:

The flag is verified on these two functions of one game. The `$at` table as a sign of the flag is already in
`finding/at-indexed-jump-table-is-no-split-addresses.md`.
