---
title: Record members loaded twice with no store between: the sum before them was written in both arms
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

An N64 game's sky drawer, 202 instructions. A quotient is guarded against zero, and the sum that reads it stands once after the join, but the
members it loads are loaded again a few instructions later: `lw $v0, 0x48($s3); ..; lw $v1, 0x50($s3); ..; lw $a1, 0x48($s3)`, with no store,
call or label between. One sum after the `if` never gives the second load: cse keeps the first.

The source had the whole sum in each arm:

```c
if (dist != 0) {
    horizon = view->height / 2 - out[1] * view->focal / dist + view->y;
} else {
    horizon = view->height / 2 - out[1] * view->focal + view->y;
}
```

At cse time the two sums end at a label, so what follows starts with nothing known and loads the members afresh; jump2 then cross-jumps the equal
tails into one run, and the label moves up out of sight. The sign to look for is a value loaded twice in straight-line code below a join.

Measured with the app's judge: the draft's shape 1580 -> 350 with the sum in both arms and a copy taken inside the guard (`y = horizon;` after
`if (horizon >= 0)`, the target's `move $s1, $a0` in the `bltz` slot). Then an `f32` local that is dead by then takes the last factor
(`ratio = 1.0f - (..);`) and the second term is added in its own statement after the call (`u += ..;`): 285 -> 265 and 20 alone, 0 together.
A typed rewrite was 2639, 330, 25 and 0 in four compiles.

Failed: the search's best (670) divided by the wrong local and held the join open with `do { } while (0)`; no chain leaves it.

Verified on this function. decomp-repair rules `zero_guarded_quotient_sum_into_arms` and `float_complement_factor_dead_local_sum_in_two_steps`
(#6492) take the draft's shape to 0 with one library step between them.
