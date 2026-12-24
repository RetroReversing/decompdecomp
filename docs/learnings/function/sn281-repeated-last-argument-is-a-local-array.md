---
title: SN 2.8.1 -O2, a call's last argument written twice is a local line array
kind: function
compiler: sn-n64-281 -O2
evidence: verified
date: 2026-12-24
---

A 43-instruction screen title function of an N64 bowling game, `sn-n64-281 -G0 -mips3 -O2 -mgas -meb
-mcpu=VR4300 -mhard-float -mfp64` (its compiler range says `-O1`, which scores 2136). The target stores a value to
`0x18($sp)`, then the fifth argument to `0x10($sp)`, then the sixth to `0x14($sp)` in the call's delay slot, with a
0x28 frame. m2c reads that as seven arguments, the last two the same.

The source change: `f(..., x, x);` becomes `{ void *lines[2]; lines[0] = (void *) x; f(..., x); }` (a two-word array
that is only written). Measured with the app's judge: 61 -> 0; the machine draft goes 2326 -> 2005.

Failed experiments: seven arguments in any spelling or prototype, 61; a `volatile s32` local also gives 0; a
one-element array is removed and leaves the frame 8 bytes short (156); passing `lines[0]` itself, 385.

One function. The rewrite is decomp-repair's `extra_argument_frame_local` rule (decomp-repair #5322).
