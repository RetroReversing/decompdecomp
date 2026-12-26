---
title: multu whose mfhi is never read, a branch into another branch's delay slot, and a frame not a multiple of 8 are hand-written assembly
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

Three neighbouring functions of one N64 game (63, 63 and 138 instructions: list walks that test a sphere against stored objects) stayed at 2480 to
5377 over many attempts. They are set aside as assembly. What shows it, strongest first:

- **A `bgez` whose target is the delay slot of a `b`.** GCC's reorg never leaves a label inside a filled slot, and the assembler fills or nops
  the slots GCC leaves to it. In the game's 927 functions only the 138-instruction one has it, twice.
- **`addiu $sp, $sp, -0x1C`, with `$s0` saved at `0($sp)`.** GCC rounds an o32 frame to 8 bytes. Also the only one in the game.
- **`multu rX, rX; mflo rX` and no `mfhi`.** KMC GCC 2.7.2 writes `mult` for a 32-bit product whatever the signedness, and also for
  `(u32) ((u64) a * a)`; it writes `multu` only for a 64-bit product or a division by a constant, which read `mfhi`. The same C gives `mult`
  under sn-n64-281, sn-n64-272-0001, sn-n64-272-0006, gcc-2.8.1-pm and gcc-egcs-2.91.66. Elsewhere in the game
  only a 13-instruction 64-bit multiply, filed as assembly too, has a `multu` with no `mfhi`.
  Look further than the next few instructions: the scheduler put one six below its `multu`.
- **Three `nop`s between `mflo` and the next multiply.** Those six compilers leave two. Ten functions of the game have three: these three and seven
  of its hand-written matrix file. (hand-written-fixed-point-math-file-signs.md)
- A `nop` after a load whose result the next instruction reads, in `-mips3` code.

The two 63-instruction leaves have only the `multu` and the three `nop`s, so they rest on the `multu` control and on standing in one block with the third.

Not tested: IDO, which writes `multu` for unsigned products; the check is only for games built with GCC.
