---
title: A float zero set before the loop is made again at its compare in $f16 (SN GCC 2.7.2)
kind: finding
compiler: SN GCC 2.7.2 (sn-n64-272-0001-as0004), -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-30
families: loop_zero_compare_local_before_loop
---

What the function looked like: a 565-instruction N64 function with a long outer `for` loop full of calls. One test in it
reads a float global against zero, and only its two rows differed: the target has `mtc1 $zero, $f16; c.le.s $f0, $f16`,
ours had `$f20` (a local cleared just above the test and used again later) or, with the literal, `$f2` against `$f0`.

The rule: a constant in call-clobbered `$f16`, made right where it is read while `$f0`..`$f14` are free there, belongs to a
value with no register of its own. A float local set to a constant before the loop has a `REG_EQUIV` constant and lives
across the whole loop; it comes last in global allocation and gets no register, and reload makes the constant again at each
read. The literals 76.0 and 114.0 in the same function, hoisted by the loop optimizer, are reloaded into `$f16` the same way.
So look for the constant outside the loop, not at the test.

The source change: `zero = 0.0f; for (k = 0; k < count; k++) { ... if (!(G <= zero)) { ... } }`, the assignment being the
last statement before the loop. Scores from the standalone judge, then 0 from the app:

- from the reused local, 10 -> 0; from the literal, 15 -> 0

Failed experiments that would otherwise be repeated:

- the literal in any spelling (`0.0f`, `0`, operands turned round, an empty `then` arm): 15; `G > 0.0f` gives `c.lt.s`: 410
- the test sharing another of the function's float locals: 10 to 3470
- the zero set at the top of the function or before the first call: these two rows are right, but another constant's load
  moves up (270)
- the zero set as the first statement of the loop body (220), or in the arm before the `* 114.0` products (20): it is hoisted,
  and then 114.0 no longer is. Set between those products it is exact too, but it is a less natural place

What is controlled evidence and what is one function: the exact bytes are one function's. The placements above were each
judged on it. That the zero has no allocated register was read in the `lreg` and `greg` dumps. decomp-repair's rule
`loop_zero_compare_local_before_loop` makes the change from both starting forms.
