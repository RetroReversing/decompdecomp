---
title: SN 2.8.1 centred text offset, halved before a call and in a block local at a call argument
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mfp64
evidence: observation
date: 2026-12-24
---

An N64 function (129 instructions, sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64) that draws a
centred box and lines of text. Judged by the app: 410 -> 160 -> 0.

The source change, and the measured result before and after:

1. `t = o->h; box(w, t, 0, 0); y = ((K - t) >> 1) + C; i = 0;` with `s16 y` becomes
   `y = (K - o->h) >> 1; box(w, o->h, 0, 0); i = 0; y += C;` with `s32 y`, passed as `(s16)y` (410 -> 160). The target then
   keeps a `nop` after the call before this one, computes the difference in `$v0` and shifts in the `jal` delay slot.
2. `f(.., (s16)(((K - o->h) >> 1) + (o->n - 1) * S + C), ..)` becomes a block with `s32 half = (K - o->h) >> 1;` and
   `(s16)((o->n - 1) * S + half + C)`, at both calls (410 -> 250 alone, 160 -> 0 after step 1). The `addu` takes the
   product first and the halved value keeps the argument register.

Failed experiments that would otherwise be repeated: widening `y` alone (410), the shift moved with `s16 y` (470),
the halved term written second in one expression (945, both loads change places), one function-wide local for it (440).
Repairs: decomp-repair `shift_before_call_wide_result`, `halved_difference_argument_block_local` (#5287).

What is controlled evidence and what is one function: one function; each score above is a judged compile of that edit.
