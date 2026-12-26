---
title: a fixed-point matrix file whose scores stay in the thousands is hand-written: which signs hold against matched code and which do not
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

One N64 game (KMC GCC 2.7.2) has 16 functions from 0x80057730 to 0x800595A0, all starting at 16-byte boundaries: 3x3 multiply, transpose,
matrix by vector in three precisions, rotation from angles, fixed to `Mtx`. Eight were filed as assembly by the app's tests (trapping `sub`, a
leaf starting in `$t0` or `$t8`), and eight stayed open at 45 to 39515 because their inputs start in `$a2`, `$a3` or `$t7`, or they save `$s`
registers. All eight are set aside.

Signs, checked against the matched functions of the N64 projects in one home (119614 in GCC games, 50681 in IDO games) unless said otherwise:

- The strongest: one 64-bit accumulation reads its high word with a second `mflo` (`mflo $t8; mflo $t9`), the others with `mfhi`: a slip.
- `$s0` saved in the highest slot down to `$s7` in the lowest. GCC saves the other way round (this game only: 236 matched functions ascending,
  2 mixed, none descending).
- `mflo $v0; mfhi $v1` with `sltu` carries: low word first, where big-endian GCC keeps the high word in the lower register. Three matched
  functions of GCC games have the same registers, so it needs a second sign.
- A leaf with five or more temporaries that never names `$v0`/`$v1`. The transpose (`lw $a2; lw $a3; lw $t0 .. $t6`, nine stores) rests on this
  and on its place in the file: the same C put its first two loads in `$v0` and `$v1` under KMC, four SN builds and both IDOs. 91 matched
  functions of GCC games do it; those opened were IDO-compiled, not GCC's.
- `addiu $t1, $zero, 0x1000; sll $t1, $t1, 4; srl $t4, $t1, 16`: constants built and never folded. GCC folds them at `-O1` and `-O2`.

Not a sign: an `$s` register saved, restored and never used. 25 matched functions of GCC games do that (zlib's adler32 among them) and 71 of
IDO games.

So before tuning such a function, look at its neighbours: a run of functions on 16-byte boundaries, some already filed as assembly, may be one file.
