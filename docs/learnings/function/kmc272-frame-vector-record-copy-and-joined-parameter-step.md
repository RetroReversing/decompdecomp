---
title: A frame vector stored through a pointer is one record copy, and a parameter's step and shift are one statement
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 128-instruction N64 bounce response, stuck at 355 with register rows in its saved registers. Its neighbour does the same
in three dimensions; that function's matched C, cut down to two, was exact at the first compile. (The neighbour's own
saved best went 115 -> 0 by stripping its `do { } while (0)` fences: read `plain_best.py`'s line first.)

What separated the old best from 0, each step on top of the last:

- three word stores from a frame array, the last staged in a local, written as one record assignment: 355 -> 161. The
  target loads three words off `$sp` (`lw $v0; lw $v1; lw $a0`), then stores the three;
- `arg4 += 1; arg4 >>= 8;` written `arg4 = (arg4 + 1) >> 8;`: 161 -> 116. The target keeps the sum in a temporary,
  `addiu $v1, $s2, 0x1; sra $s2, $v1, 8`;
- existing families from there: `explicit_loop_backedge` 6, `stack_array_sentinel_split` 0.

By hand, dropping a call's stray fourth argument did what `explicit_loop_backedge` did (6).

Library rules (decomp-repair #6361): `array_triple_struct_copy` has the frame-to-pointer direction, and
`parameter_step_shift_joined` is new.
