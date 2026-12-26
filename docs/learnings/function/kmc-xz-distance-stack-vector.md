---
title: two float differences stored 8 bytes apart on the stack are the x and z of one local vector (KMC GCC 2.7.2, 1 -> 0)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 23-instruction N64 distance, `sqrtf(dx * dx + dz * dz)`. The target stores the differences with `swc1` at `0x10($sp)` and `0x18($sp)` and
never reads them back. The saved best had two plain floats made to live in memory with `(void)&dx;` fences: every instruction right, the
second store at `0x14($sp)` (score 1).

Source change: `Vec3 d; d.x = ..; d.z = ..; return sqrtf(d.x * d.x + d.z * d.z);`, `y` never written. 1 -> 0 at the first compile, judged by
the app. `f32 d[3]` with `d[0]` and `d[2]` gives the same bytes.

Failed before: array and alignment trials on the separate floats, 377 children of the library's families. decomp-repair
`float_difference_pair_stack_vector` had the shape for m2c's plain draft; it now takes the fenced form too (#6249), and its child is 0 from
the saved best.
