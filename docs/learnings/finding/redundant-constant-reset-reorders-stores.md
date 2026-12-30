---
title: a constant set again leaves no instruction but reorders the stores around it
kind: finding
compiler: SN GCC 2.7.2 -O2
evidence: verified
date: 2026-12-30
---

What the function (or case) looked like and the exact compiler and flags:

A 399-instruction N64 function that fills twelve vertex records with constants, straight line, then draws them
(`sn-n64-272-0001-as0004 -G0 -mips3 -mgp32 -mfp32 -O2`). Each coordinate constant is loaded again for every record (`addiu $a2,
$zero, -0x32`, later `0x32`, `0x1f4`), always in its component's register; `0xff` and `0xd0` are loaded once. Three records store
their colour bytes (`sb`) before the position (`sh`), the others after it. The near-miss differed only in where a few `addiu`
constants stood.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, the last one confirmed by the app (matched, 0). All literals 10953; `x`, `y`, `z` as locals set before each record
2045; `r`, `g`, `b`, `a` locals as well, the shadow records' `r = g = 0; b = 0xFF;` 1760; the same with `r = g = b = 0; b = 0xFF;` 0.
Every record stores its fields in one order in the source.

The reason, read from the `flow`, `sched` and `sched2` dumps: cse drops `b = 0xFF` when `b` already holds 0xFF, but not when `b` was 0
in between. That assignment reaches the first scheduler, and as its register already holds 255 it is removed later and leaves no
instruction. In the scheduler it must stay after the earlier record's uses of `b`, so those colour stores become ready late (it works
bottom up) and end up above the coordinate's load and the position stores. The order of the assignments decides which of two waiting
constants goes first: alpha and colour before `x`, `y`, `z`. After the coordinates it is 330 in the shadow records, 20 in the first.

So when a few constants or stores stand in an order no statement order gives, look for a local set again to the value it already had
(compare the `[reg = constant]` sets of the `sched` dump with the final assembly): the missing piece may leave no instruction.

Failed experiments that would otherwise be repeated:

Copying the target's store order into the source and hill climbing over about 540 orders of the assignments, with literal `0xFF`
colours, stopped at 350. No mix of chained or separate colour assignments, orders of `r`, `g`, `b`, and `u8` or `s32` locals beat 1760 while
`b` was never 0 (144 tried). Resetting one colour local in every shadow record, between its green and blue stores, scored 10835.

What is controlled evidence and what is one function:

One function, with each edit undone alone as above. Whether other GCC 2.7.2 builds behave the same was seen only for KMC with `-g`,
which is exact on the same C.
