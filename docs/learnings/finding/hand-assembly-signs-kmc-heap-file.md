---
title: Signs that a small ordinary-looking leaf is hand-written assembly, not C under another profile (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

An N64 game's heap (a free-bytes sum, two allocators, a free, a block check and a memory fill, 13 to 65 instructions).
None has an instruction a compiler can't emit, so they stayed open for weeks with scores of 225 to 6490.

The source change, and the measured result before and after (scores, the judge used):

None: they were set aside as assembly. Read from the target's own instructions, in minutes:
- **A free lower register skipped in a leaf.** GCC hands out `$v0`, `$v1`, `$a0`.. in order. With no call and no argument
  that prefers it, a local in `$a3` while `$a1` and `$a2` are never used, or a one-line `G++` in `$t1` at the function's
  first instruction, is a programmer's convention (here the same one in every routine of the file).
- **A branch whose slot isn't filled from just above it.** `addiu $a0, $a0, 4; bnez $a3, L; addiu $a3, $a3, -1`:
  reorg.c's `fill_simple_delay_slots` takes the independent instruction before the branch first, so C gives
  `bnez; addiu $a0, $a0, 4`. The same for a `nop` slot under an independent instruction.
- **`b` (`beq $zero, $zero`) for an unconditional jump.** The game's 669 matched functions have 403 `j` and no `b`.
- **A load-delay `nop` in a `-mips3` game** (`lw $v0; nop; beqz $v0`). In the matched functions a `nop` after an integer
  load is only the `mflo`-to-`mult`/`div` hazard: look at the instruction before the load.
- **`sw $ra` into a data structure** in a leaf with no frame.
- **Functions packed with no alignment between them**, next to files already known to be assembly.

Failed experiments that would otherwise be repeated:

A faithful plain C version of the fill scores 810 under KMC 2.7.2 at `-O2`, `-O1` and `-mips1` and under sn-n64-272-0001,
710 under sn-n64-281; the block check 1240, and 1135 under `-mips1`. The saved 225 for the fill was a wrong program.

What is controlled evidence and what is one function:

One game. The delay slot rule is read from reorg.c and seen in every C tried; it assumes no label sits between the
independent instruction and the branch. A single sign is a lead; here each routine has at least two.
