---
title: a copy taken after an if/else disappears; set in both arms it stays (y = x = A)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function looked like: a ring heap's allocator picks a start value in an `if`/`else` and a second local copies it for
the loop that follows. The target has `and $t4` in one arm and `move $t4, $t5` in the other, then `move $a2, $t4` and a
`subu` that reads the copy `$a2`.

`if (p != NULL) { top = p->start & ~7; } else { top = end; } hi = top; room = hi - lo;` never keeps that copy: cse puts both
locals in one class, the one that lives longer (`top`) stands for the other, `room` reads `top`, and `hi` is dead until the
loop sets it. The source set both in each arm, `hi = top = p->start & ~7;` and `hi = top = end;`. The use is then in
another block and keeps `hi`, and jump2 cross-jumps the two moves into the one the target shows.

Measured with the exact judge: copy after the join 385, `top = hi = (c) ? A : B` 290, `gap = hi - lo; top = hi; room = gap;`
60 (the copy the other way round, twelve register rows), set in each arm 0. The app recorded 0.

Failed experiments: moving `room = hi - lo` below the next `if` (the copy still goes); a third local for the arms'
value; `room = (hi = top) - lo`.

decomp-repair rule `chosen_value_copied_in_each_arm` makes the edit (385 -> 0).
