---
title: GBA code whose call-result copy sits between the next call's arguments was scheduled: it is GCC 2.96 (camelot-gcc), not agbcc
kind: finding
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: controlled
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 20-instruction GBA wrapper in a project set to `agbcc -mthumb-interwork -O2`: `r = f(K1); g(K2, K1); h(); return r;`.
After the first `bl` the target has `adds r1, r4, #0; adds r5, r0, #0; ldr r0, =K2`: the second argument is set before
the result is saved. agbcc writes `adds r5, r0, #0; ldr r0, =K2; adds r1, r4, #0`. Four rows, 2 register and 2 order.

The source change, and the measured result before and after (scores, the judge used):

No C change. agbcc, old_agbcc and prodg-gba-2.95.2: 70. `camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi`: 0, and
the app recorded the match under that profile. Its duplicate at another address went 70 -> 0 the same way.

The rule: agbcc does not schedule Thumb code; GCC 2.96 at `-O2` runs the second scheduler after register allocation. With
`-fno-schedule-insns2` camelot-gcc gives exactly agbcc's four wrong rows (70); with only `-fno-schedule-insns` it is
still 0. So a result copy or an argument out of source order round a `bl` names the compiler, as do constants built in
interleaved pairs (`movs r1, #0x80; movs r3, #0xA0; lsls r1, r1, #6; lsls r3, r3, #0xB`) and scratch values that take `r3`
before `r0`. Pass `-mthumb` explicitly, and leave out the toolchain's default `-fcall-used-r4`: here `r4` is saved.

Failed experiments that would otherwise be repeated:

Under agbcc, both constants or one in locals, the result through a second local, and either call in a
`do { } while (0)`: five of six spellings compiled to identical instructions (70), the sixth was 625. The whole repair library
(`prove_chain.py --families all`) found nothing better than 70. agbcc's `-fschedule-insns2` gave no verdict.

What is controlled evidence and what is one function:

Controlled: the scheduler flag alone switches between 70 and 0 on the same C. The other two signs were read in
neighbouring functions of the same game, not tested. camelot-gcc may stand in for a related GCC release.
