---
title: GBA near misses under GCC 2.96 -freorder-blocks were GCC 3.0 at plain -O2
kind: finding
compiler: GCC 3.0 arm-elf -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi (camelot-gcc GCC 2.96 for comparison)
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a game whose short Thumb functions take `r3` first
and match under `camelot-gcc` (GCC 2.96), while many larger ones only come close. With `-freorder-blocks` added, 171 of 356
saved bests improved and 11 got worse, which read as "2.96 with an odd flag". It is GCC 3.0, where that pass is on at `-O2`.

The rule: GCC 3.0's `toplev.c` sets `flag_reorder_blocks`, `flag_guess_branch_prob` and `flag_rename_registers` at
`-O2`; the 2.96 snapshot sets none of them. So when a game needs `-freorder-blocks` under 2.96, or needs `-O1
-freorder-blocks` for one function and `-O2` for the next, suspect GCC 3.0 before spelling anything. Branch guessing decides
which arm goes behind the epilogue: with `-fno-guess-branch-probability` 12 matched functions stopped matching.

The source change, and the measured result before and after (scores, the judge used): none. GCC 3.0 was built from the
`gcc-3.0` folder of the `camelot-gcc-source` pack and run by the isolated judge in place of `camelot-gcc`. Every score
below is the same C under 2.96 `-O2 -freorder-blocks`, then 3.0 `-O2`.

- 63 of 64 matched functions of 10 or more instructions are exact under 3.0. Three of them are not under 2.96 `-O2
  -freorder-blocks` (235, 470, 470).
- 22 open functions, copies in the ROM's second half included, are exact under 3.0, one of them under 2.96 too. Among
  them: 1165 -> 0, 1150 -> 0, 635 -> 0, 590 -> 0, 435 -> 0, 420 -> 0, 200 -> 0, 60 -> 0 and 20 -> 0.
- Of 301 open Thumb functions that compile, 133 are closer under 3.0, 44 closer under 2.96 and 124 the same. The saved C
  had been tuned under agbcc or 2.96, so the 44 are not evidence against 3.0.
- The game's ARM functions follow it as well: 1525 (agbcc_arm) -> 35, 1145 -> 20, 1305 -> 270, none exact yet.

Failed experiments that would otherwise be repeated:

- Under 2.96, `-O3`, `-fcall-used-r4`, `-fno-strict-aliasing`, `-fno-builtin -ffreestanding` and `-mcpu=arm7tdmi` left out
  explain none of the leftovers. `-fcall-used-r4`, Camelot's own flag, breaks matched functions.
- Four functions are exact only with `-fno-gcse` added to 3.0 `-O2`, and that flag breaks four matched ones, so it is not
  the game's setting.

What is controlled evidence and what is one function: only the compiler changed, over one game. The exact release is not
settled: 3.0 is the only GCC 3 for Arm tried, and the four `-fno-gcse` functions may mean a later 3.0.x or 3.x whose
gcse differs (hypothesis). No match was recorded in the app under 3.0: it has no such toolchain yet.

The same game holds an island of older code (the PC link routines) that takes `r0` first. All of its matched functions are
exact under one compiler, `old_agbcc -mthumb-interwork -O2`, where plain `agbcc` misses three: two leaf functions (205 and
355, exact with `-fprologue-bugfix`) and a read-modify-write loop (265). One saved source was 205 there until its hardware register was read through
`volatile u16 *`, then 0 under both. Try `old_agbcc` over a whole island before giving its functions flags of their own.
