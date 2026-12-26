---
title: A state field compared and set is read each time, not kept in a local; a frame vector set in index order (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 305-instruction N64 camera controller: buttons, then an analog stick, choose one of five moves. Each move turns the
camera's yaw into a matrix, starts an animation and stores a rotated vector. The saved best scored 1425.

A typed rewrite from the target (records for the camera and its state, `abs()`, an else-if chain, the repeated steps as
macros) was exact on the second compile. The first, with `ABS(a)` as a ternary over a `s8` global, was 2465: the target's
`bltzl $v0, ..; negu $v0, $v0` is the compiler's own `abs`.

The same match as edits of the saved best (standalone judge):

- 1425 -> 635: a guard the best had lost. The target halves the step only when two fields are equal (`lw; lw; bne;
  srl $v0, $a0, 31; addu; sra 1`); the best halved it always.
- 635 -> 620: one scratch local for two values split in two.
- 620 -> 180: `t = F(st, 0xBC); F(st, 0xA0) = 1; F(st, 0xA4) = 0; if (F(st, 0xA8) != t) { F(st, 0xA8) = t; .. }` with the
  field read where it is compared and where it is stored, all seven copies at once. The local puts its own load first
  (`lw $v1, 0xac($s0); lw $v0, 0xa8($s0)`, the target has them the other way round) and shares a load with the test before it.
- 180 -> 0: `v[0] = 0; v[1] = yaw; v[2] = 0;` for m2c's `v[0] = 0; v[2] = 0; v[1] = yaw;`. In index order the second
  `sw $zero` comes out after the load, beside the call's arguments.

decomp-repair rules `state_field_start_reads_uncached` and `frame_vector_middle_load_in_order` make the last two steps.
The library had stalled at 420: `field_pointer_local_read_again` drops such locals one at a time.
