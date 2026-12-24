---
title: A float global argument read as a record member loads with lw
kind: finding
compiler: gcc-2.7.2-kmc -O2 -g
evidence: controlled
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: an N64 screen drawer of 234 instructions
passed three adjacent float globals to a call's f32 parameters after a pointer. The target loads each with one
`lw $aN, %lo(G)($aN)`. Flags: `-G0 -mips3 -mgp32 -mfp32 -O2 -g`.

The source change, and the measured result before and after (scores, the judge used): plain `extern f32 G;` passed by
name compiles to `lwc1 $fN; mfc1 $aN` (1810). `((Vec3f *) &G)->x`, or a record declaration, gives `lw` (0, the app's judge).

Failed experiments that would otherwise be repeated: `*(f32 *) &G` folds back to the scalar (1810).

What is controlled evidence and what is one function: the three spellings were compared with nothing else changed, on
one function. decomp-repair rule `float_global_argument_member_read`.
