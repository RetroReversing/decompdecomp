---
title: One address register for a stepped record: read its members into locals first, set the member address last
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-26
---

A loop over an array of records that passes one member's address and reads two others: the target keeps one register,
`addiu $s0, $v1, 0xC; move $a1, $s0`, reads `lh $a2, -6($s0)` and `lh $v0, -4($s0)` off it and steps it from itself
(`addiu $s0, $s0, 0x3C`). A 70-instruction vertex transform walker, SN GCC 2.8.1 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp64`.

The source: a stepped record pointer, the reads in locals and the address in a local set after them:
`do { s32 n = c->count; s32 v = c->vtx; m = c->mtx; f(&dst[v], m, n, &src[v]); j++; c++; } while (j < limit);`, with the guard
`if (j < row->count) { limit = row->count; ..`. Two byte cursors stepped one from the other scored 5; this is 0 in the app's judge.
decomp-repair rule `twin_byte_cursors_record_step` (#6299) makes it from the best.

Failed: the members read in the call's arguments, or the address set before the reads: loop.c makes two registers
(`c + 6` and `c + 0xC`), 1361 against 0. A plain `for` with the bound in a local 110; the bound read from memory in the test 796. The pointer
stepped before the counter 210; the counter stepped at the loop's head 260.

One function; the order dependence is measured, its cause in loop.c's combination of induction variables was not read.
