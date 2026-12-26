---
title: A sound sequence's note reader: one byte local for three jobs, a goto loop and an inlined envelope setter
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 321-instruction N64 sequence note reader (runs a command table, then sets up the next note), saved best 6830. Written from the target with
the channel record of its matched neighbours and the envelope setter of another matched function pasted in as `static inline`, it was 1095
at the first compile. Then:
- the note number an `s32`, not `u8` (825);
- the command loop as `if (p != 0) { loop: ..; if (p != 0) goto loop; }` (370): as a `while`, `for` or `do` GCC's loop pass takes the command
  table's address out into a saved register, where the target builds it on every pass (`lui $at; addu; lw %lo`). `for`, `while (1)`,
  a function-pointer local and a stepped cursor were 455 to 785;
- the byte compared with the last one sent held in a `u8` block local (15);
- one `u8` local for the command, the length's first byte and the hand-made sign extension (0): with its own local the last sits in `$v0`,
  not `$a0`. When one temporary is in the register another temporary of its type had, try that local.

`f += (b & 0x80) ? b - 0x100 : b;` is exact; an inline sign-extending helper was far off (1795 against 825).

The draft was another program (words read for bytes and floats, a cursor read one past). decomp-repair #6766 has five rules for its shapes:
6830 -> 4505 together, and existing families go on from there.
