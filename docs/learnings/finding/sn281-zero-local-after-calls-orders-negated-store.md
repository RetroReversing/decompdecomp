---
title: A zero local set before the calls lets its stores pass a negated store and swaps two float registers (SN 2.8.1)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:
An 86-instruction N64 matrix builder: three calls that return sines and cosines through the frame, products, `m[9] = -sx`,
six zeros stored through a float local, a corner of one. Only 11 register rows left: `sx` and `cx` swapped between `$f6` and
`$f8`. SN GCC 2.8.1 -G0 -mips3 -O2 -mfp32.

The source change, and the measured result before and after (scores, the judge used):
Exact judge, 55 -> 0: `zero = 0.0f;` moved from the declaration to after the calls, directly behind `m[9] = -sx;`, with its
six stores and the corner's store following. The `.sched` dump gives the reason: an insn's priority is its longest path from
the block's start. A zero set before the calls has priority 1 and its stores 4, the negated store 5, so the first
scheduler puts the zeros above the negation, `sx` lives longer, and local-alloc (refs weighted over length) takes `cx`
first. Set after the calls, the zero's stores have priority 5 too and keep the written order.
decomp-repair rule `matrix_zero_local_set_after_negated_store` (RetroReversing/decomp-repair#8319).

Failed experiments that would otherwise be repeated:
Every single statement move with the zero set in its declaration (215 stay at 55, none lower). The zero alone moved
730-1030, without the negated store 527, the negated store last 1127.

What is controlled evidence and what is one function:
One function; the priorities are read from the dumps of both sources.
