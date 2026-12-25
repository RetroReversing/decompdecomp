---
title: A global's %hi kept in a saved register across a call while its %lo is added again: a one-shot loop round the stores between (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-25
---

A 546-instruction match-title screen of an N64 game, `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
-mfp64`: three arms that format text with `sprintf` and draw it, the last with a six-case jump table. Its saved best (5465)
had one switch arm missing and read each record pointer once into a local.

Written from the target with typed records, every member read again where the target reads it again, it judged 855 at the
first compile. The rest, with the app's judge:

| edit | score |
| --- | --- |
| typed rewrite, the arms sharing one `state` and one `slot` local | 855 |
| each arm its own locals (`local_web_split`) | 425 |
| the pending record read through an inline accessor in the subscript, `T[pendingIndex(&G)]` | 215 |
| the two coordinate stores of the middle arm in `do { } while (0)` (`arm_head_loop_note`) | 0 |

**A shared `lui`, a second `addiu`.** The target tests a global's first member and uses its record after a call:

    lui  $s0, %hi(G);  lw $v0, %lo(G)($s0);  beqz $v0, ..
    ...  sh 0x10($a0);  jal queue;  sh 0x12($a0)
    addiu $s1, $s0, %lo(G);  lw $v0, 0xC4($s1)

Plain C computes the whole address ahead of the branch (`addiu $s1, $v0, %lo(G)`) and keeps that. The first cse stops at a
loop's end note and the one after loop.c does not. So with a one-shot loop between the test and the later use, the first
cse gives the later use an address of its own and the test's unused sum is deleted; the second cse then shares only the
`high`. (Read from the dumps and cse.c's `after_loop` test; the pass order is GCC 2.8.1's.) The original was probably a
macro that sets the record's position. The loop must hold only the stores: with the call inside too, or round the call
alone, three instructions after it change order (270).

**A table's `lui` ahead of the record's.** `lui $v1, %hi(T); lui $s0, %hi(G); addiu $s0, $s0, %lo(G); addiu $s0, $s0, 0x34`
means the record's address is formed inside the subscript of `T`. The inline accessor does it, and so does
`T[(r = &G, q = &r->pending)->index]` (210 -> 0, decomp-repair rule `subscript_pointer_pair_embedded`); embedding only
the second assignment stalls at 80.

Failed experiments that would otherwise be repeated, all still 215 for the one-shot row: the test through an inline
`isActive()` in five spellings, the test written twice with `&&`. A pointer local set again after the call is worse (915), and
so is one generic pointer reused for the record between (1025). The global declared as a plain `s32` left its score
unchanged too.

One function is the evidence for each part; the cse explanation is read from the source, not isolated by a test.
