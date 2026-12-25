---
title: ido-5.3-tables4 runs natively on macOS, patched before ido-static-recomp recompiles it
kind: finding
compiler: ido-5.3-tables4 -O2 -mips2 -G 0 -32 -non_shared -Xcpluscomm
evidence: controlled
date: 2026-12-25
---

A compiler made by changing bytes of an IRIX program needs no emulator on a Mac: ido-static-recomp recompiles the IRIX
programs from their MIPS code, so changing `usr/lib/cfe` in its source archive (v1.2, `ido/5.3/usr/lib/cfe`, the same
SHA-256 as the Linux `ido-5.3-tables4` pack's cfe) before `make` gives the changed compiler as native arm64 programs.
About 35 s with two jobs; Apple's `make` (GNU 3.81) works when `MAKE=make` replaces the Makefile's `gmake`.

Controlled, on homemade sources (loops, floats, struct copies, 64-bit division, switches of 3, 5 and 8 cases and sparse
ones) at `-O2`, `-O1` and `-g`:

- Unpatched, the built programs make the same objects as the v1.2 macOS release's. With `-g` this needs both run from
  one path: `.mdebug` records the compiler's command line, so a build elsewhere differs by the path's length only.
- Patched, only the four-case dense switches differ from stock: a `beq` chain becomes `sltiu $at, $t6, 4` and a jump
  table.

- Two game functions matched earlier with the Linux pack under its IRIX emulator (`handleEnemyButtonInput`, 150
  instructions, and `setMusicFadeMode`, 64) score 0 with the native build and the app's judge. A third open one
  (`func_802DF5EC`, 331) went 150 -> 0 once its added empty `case 5:` was deleted.
- Two more functions of that game wait for this pack, measured under stock `ido-5.3` with an added empty fifth case: both
  score 150 and differ from the target in one instruction, `sltiu $at, ..., 5` for 4 (`func_80311B70`, `func_80319E80`).
  Expected to be exact under the pack; not measured, it was not installed there.

Not compared: the two builds' objects file for file.
