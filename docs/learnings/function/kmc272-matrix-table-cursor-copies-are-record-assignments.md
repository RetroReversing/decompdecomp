---
title: Sixteen-byte cursor copy loops with a spare move of the destination are record assignments (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

A set-up function that fills a table of eight 0x40-byte matrices from one view matrix (195 instructions, an N64 game). Its saved
best had every copy as a loop over 16-byte record cursors, `do { *dst = *src; src++; dst++; } while (src != end);`, and
differed only by registers and two missing `move $a2, $v0` after `lui $v0; addiu $v0`.

The source change, from the saved best scoring 285 (app's judge, standalone): the last three loops as
`*(Block64 *) D = *(Block64 *) S;` with a 64-byte record: 0. One loop at a time gives 220 to 395. A typed rewrite from the
target (`FixMtx m[8]`, whole assignments, elements by index, `u32` counter) was 200 at the first compile with an `s32`
counter (`slti` for `sltiu`) and 0 with `u32`.

The block move puts the destination's address in a register and copies it to the cursor it steps; no spelling of the
written loop does (earlier attempts reordered the pointers' initialisers and the steps: 285 to 420).

decomp-repair rule `record_cursor_copy_loop_struct_assign` (285 -> 0). One function; the copies' scores are controlled.
