---
title: A GBA game whose short functions load into r3 first was built with GCC 2.96, not agbcc
kind: finding
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a getter in a project set to
`agbcc -mthumb-interwork -O2`. Every instruction was right and only registers differed: the target has
`ldr r3, [pc, #4]; ldr r3, [r3]; ldr r0, [r3, #0x70]; bx lr` where agbcc writes `r0` in all three.

The rule: agbcc defines no `REG_ALLOC_ORDER` in its `thumb.h`, so a free scratch value takes the lowest register, `r0`.
GCC 2.96 has Thumb in `config/arm/arm.h`, whose `REG_ALLOC_ORDER` starts `3, 2, 1, 0, 12, 14, 4`: a scratch value with
no preference takes `r3`, then `r2`. When a small leaf holds a literal's address in `r3` while `r0` to `r2` are free, try
the toolchain before any spelling.

The source change, and the measured result before and after (scores, the judge used):

- None. m2c's draft went 15 -> 0 with `--toolchain camelot-gcc --replace-flags='-O2 -mthumb -mthumb-interwork'`, first in
  the isolated judge, then as a `compiler_experiments` trial applied with `suggest` (the app records it matched).
  `-mthumb` is required.
- A second session matched a 14-instruction function of the same game the same way, 25 -> 0, with `-mcpu=arm7tdmi` added.
- An 8-instruction one was 15 under agbcc and 0 under camelot-gcc at both `-O2` and `-Os`, isolated judge only.

The sign over a whole game: count the register of each Thumb function's first `ldr rN, [pc, #K]`, stopping at the first
branch. In this game `r3` had 140 functions and `r0` 61. In eleven other GBA projects with over 500 functions `r3` had
16 to 70 and `r0` 110 to 420. One more project had `r3` 100 to `r0` 20, so it is worth trying the toolchain there; that
was not tested.

Failed experiments that would otherwise be repeated: the agbcc levels `-O1`, `-O3` and `-Os` all score 15, and so does
`prodg-gba-2.95.2 -mthumb-interwork -O2`. `gcc-arm-000512` and `alchemy-gcc` were not installed, so they were not tried.

What is controlled evidence and what is one function: the allocation orders are read in both compilers' sources, and three
functions of one game agree. The publisher's real compiler is not identified: another GCC with the same order (a later
2.96 or 3.x) could have built it, so check larger functions before changing a whole project. Functions this small say
nothing about Camelot's `-fcall-used-r4`, which these flags leave out.
