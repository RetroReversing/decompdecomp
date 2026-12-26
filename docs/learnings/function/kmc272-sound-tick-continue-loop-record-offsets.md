---
title: A sound driver's per-frame handler: one for with continues over a typed channel
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 154-instruction N64 sound handler run once a frame, saved best 4908. A plain `for (i = 0, v = G; i < N; i++, v++)` with
`continue` for the idle channels and a `while` for the due notes was exact at the first compile that had the right record. The saved best's
record was wrong: its byte members after 0x9E were two bytes low and three of them exchanged, so every row through the rebased register
(`$s0 = channel + 0xA2`) differed. With that record even the right C scored 4530. When all rows differ by one constant offset, check the
record against the target's displacements before the code.

m2c's untouched draft is the better start: 6119 -> 0 by the library alone (m2c_field_offset_pointer_fold 391, m2c_refinement 91,
loop_stride_from_counter 31, late_constant_local 15, comma_decrement_test 0).
