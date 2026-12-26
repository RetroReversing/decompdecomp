---
title: A 905-instruction camera and light sequence is exact from typed records; bytes in one light set are members
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 905-instruction N64 function: a `switch` with a jump table over ten states, 44 `sb` into a set of lights, a list walk, and a
player moved along a line. The saved best stood at 11795 and was wrong twice: `x < 0xFFFEC000` and `0xFF010000 / 12`
are unsigned in C, where the target has `slt` and `div`. Written once from the target with the records of the matched
allocator beside it, it judged 1905 at the first compile and 0 at the second (the app's judge). No scaffolding.

What the first compile still had wrong, all three changed together:

- the list head read before the store above it (`lui; lw` of the head, then `sw`): the head is a record's member;
- `lb` through `%lo(D)` each time where the target keeps the address in `$s1`: `extern s8 D[]`, read as `D[0]`;
- one arm sets the counter and then the state, its neighbour the state and then the counter. In the same order in both, the arms are
  cross-jumped into one.

What the target's code means here:

- `lw; blez; addiu -0x2000 (slot); sw; sw; lw; addiu` is `if (p->v > 0) { p->m = 0; p->v = 0; } p->v -= 0x2000;`. reorg.c finds
  the load at the branch's target redundant and copies the `addiu` behind it into the slot.
- `div` with `break 7` and `break 6` on two constants: the divisor is a local, `len = 0xC; step = -0xFF0000 / len;`.
- a pointer read again for each byte (`lw $v0, 0($s2); lbu; lui $at; sb`) in source order: both the read and the stored byte
  are record members. With members read and scalar bytes stored, the loads climb over the stores (19915 against 3560).

Controlled: from the saved best, decomp-repair #6710 and #6716 with `independent_statement_swap` give 11795 -> 6110 -> 3620
-> 2970 -> 1560 -> 735 -> 420 -> 185 -> 20 -> 0, with the byte stores put in address order by hand after the first step
(on the repair list: no family sorts stores to externs named by address).
