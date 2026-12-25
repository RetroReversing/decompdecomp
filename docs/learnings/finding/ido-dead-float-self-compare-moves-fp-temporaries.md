---
title: IDO -O2 dead float self-comparisons move the $f4-$f10 temporaries
kind: finding
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A large N64 vehicle animation update: instructions, stack and integer registers right, `$f4 $f6 $f8 $f10` a fixed
permutation of the target's from one row on.

The source change, and the measured result before and after (scores, the judge used):

After one assignment to a float local, `if ((v - (v * p)) == (v - (v * p))) {}` and
`if ((2.0f - (v + p)) == (2.0f - (v + p))) {}`, with `v` a float local live there and `p` a float parameter:
1340 -> 0 (the app's judge). as1 deletes the arithmetic; ugen's queue of free float registers has moved.
decomp-repair `dead_float_self_compare` offers these (RetroReversing/decomp-repair#5920).

Failed experiments that would otherwise be repeated:

The same tests after the next call scored 120 (a store moved). Either test alone left 1650 or more at the place that
matched with both.

What is controlled evidence and what is one function:

The two sources differ only in that line. One function; the queue explanation is read from ugen listings of it.
