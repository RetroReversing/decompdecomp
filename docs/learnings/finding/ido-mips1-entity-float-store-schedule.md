---
title: IDO schedules an earlier float assignment into a later call’s delay slot
kind: finding
compiler: IDO 7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-29
---

A Quake N64 entity setup routine stores a callback, state halfword,
and float time into separate fields before calling another function.
The target reads the float global before preparing the callback
address. The target's float store lands in the following call's
delay slot, after the other two stores in the assembly.

The saved draft followed the machine store order in C and scored
450 under the previous MIPS II profile. The isolated judge scored
270 under MIPS I. On that profile the existing `store_pair_move`
family moved the independent float assignment above the callback
and halfword assignments in C. This scored 0. The app independently
rejudged the source and saved the exact result with the MIPS I profile.

The target and compiler output show why machine store order alone is
insufficient to recover C statement order. This observation covers
one function and the two measured profiles. The repair used the
same field accesses and added no scaffolding.

A second entity initializer copies three coordinates and computes
its float time from a double sum. Its draft scored 1070 under
MIPS II and 680 under MIPS I. Calculating into a float local before
the callback and halfword stores scored 10. The compiler scheduled
all instructions correctly but used `$f0` for the conversion and
store where the target used `$f6`. Staging the double instead
scored 15. IDO 5.3 and IDO 7.1 `-O3` both scored 10 with the
staged float.

Writing the float field assignment directly before both other
stores scored 0. The existing `store_pair_move` family independently
emitted that exact C. The app verified the second function with the
same IDO 7.1 MIPS I profile.
