---
title: An arm's index copy written above its last load is not cross-jumped with the else-if arm's copy (`j L; move` kept)
kind: finding
compiler: SN GCC 2.7.2 (sn-n64-272-0001) -G0 -mips3 -O1 -mgas -meb -mhard-float
evidence: controlled
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 1222-instruction N64 polygon drawer (SN GCC 2.7.2, `-G0 -mips3 -O1 -mgas -meb -mhard-float`) scans 16-byte point
records for the lowest and the highest point. Each scan is `if (p[i].y < best) { three assignments } else if
((p[i].y == best) && (p[i].x < bestX)) { bestX = p[i].x; bestIdx = i; }`. In the target the first arm ends
`move $t1, $v1; lw $a2, 0($a0); j L; move $s2, $a3`: the index copy sits in the `j`'s delay slot and the `else if` arm
has its own `move $s2, $a3` before the join.

The source change, and the measured result before and after (scores, the judge used):

Written `best = p[i].y; bestX = p[i].x; bestIdx = i;` both arms end in the same `bestIdx = i;`. jump2's
`find_cross_jump` (jump.c) takes a single matching insn before a label for an unconditional jump, so the two `move`s
are merged into one and the first arm's `j` points at it; reorg then fills that `j` from above with the `best` copy,
and the join keeps a recomputed `sll $v0, $a3, 4`. 16 rows differ over the two scans (11 register, 3 different,
2 missing, 1 extra in `fast_judge.py --diff`, relocation rows aside), and the four scan registers come out permuted.

Written `best = p[i].y; bestIdx = i; bestX = p[i].x;` the first arm ends in a load, which is not what the other arm
ends in, so nothing is cross-jumped; a load cannot sit in a delay slot (the MIPS `dslot` attribute), so the copy
above it is the insn reorg takes for the `j`. Both scans changed: 16 rows -> 0, the function byte-identical
(fast_judge, then the app's judge recorded the match).

Read it from the target: a `j` out of an arm whose delay slot holds a `move` that the next arm repeats before the same
label, with a load just above the `j`, is two copies of a statement kept apart by the load after the first one.

decomp-repair rule `arm_shared_index_copy_above_load` makes the edit (all sites as one child, and one child a site).

Failed experiments that would otherwise be repeated:

- One scan alone: 2 rows left with only the lowest-point scan edited, 14 with only the highest-point scan.
- The permuted scan registers need no edit of their own: they follow from the merged tail and are right once the
  copy is above the load.
- The same function's score stays near 18000 until it is exact, because every unresolved relocation row counts as an
  operand row in the isolated judge: read the rows without `%hi`/`%lo` to see the 16.

What is controlled evidence and what is one function:

Controlled: the matched source with only this statement order undone gives the 16 rows, and the rule's child on that
source is the matched source again. One function, one compiler profile; the mechanism (cross-jumping a one-insn tail,
loads barred from delay slots) is the compiler's own and is expected wherever jump2 and reorg run, but was measured
only here.
