---
title: A bounds scan whose preheader forms a member address and then steps it is a record stepped at the top of the for
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-26
---

An 89-instruction minimum and maximum scan over 0x40-byte records. The preheader has `addiu $a0, $a2, 0x2C; addiu
$a0, $a0, 0x40`, the loop reads `-0x8($a0)`, `-0x4($a0)` and `0x0($a0)`, and the step is in the back branch's delay slot.
The best (10) differed only in the branch's target, one instruction too early: it was a `do` loop on `f32 *p = &v->z`
with `p += 16` twice, which reads every other record, so it was wrong and not only close.

`for (; i < n; i++) { v++; t = v->x; ... }` is exact (10 -> 0): loop.c makes the pointer to the last member read and
its first step itself. Subscripts `v[i].x` score 555, `v++` in the `for` header 390, a pointer to `x` 1000, and one
`p += 16` in the `do` loop 720 to 860 (earlier notes). A best whose only difference is a branch's target is worth
reading for what the loop really does. decomp-repair rule `member_pointer_walk_to_record_step_for`.
