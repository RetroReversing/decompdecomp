---
title: Two float constants of a nested loop hoisted in the wrong order; a pretest `while` leaves a second copy of its bound before the inner loop, which the outer loop hoists first
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 70-instruction N64 curve-length routine. An outer counted loop holds an inner loop on a float counter that starts at
0, steps by `0.0625f` and ends at `1.0f`. Both constants are hoisted before the outer loop (`lui $at; mtc1`), the bound
first in the target and the step first in ours, so `$f24` and `$f26` were exchanged in the `add.s` and the `c.le.s`.
Four rows, score 30.

The source change, and the measured result before and after (scores, the judge used):

`do { .. } while (t <= 1.0f);` as `while (t <= 1.0f) { .. }`, with `t = 0.0f;` before it: 30 -> 0 (the app's judge). The
label and backward goto that `explicit_loop_backedge` writes scores 30 too. A typed source with two `for` loops was also
exact at its first compile.

Why, from the `.jump` and `.loop` dumps of the do/while and the typed `for` source: jump.c copies a pretest loop's exit
test to the loop's entry. cse later drops the entry branch, since `0 <= 1`, but by then loop.c has run. In the outer
loop's list of movables that copy of `1.0f` comes first ("move-insn savings 2"), and the inner loop's own copy, moved
out behind the step's, only "matches" it. The do/while has no entry copy, so the order is the body's: step, then bound.

decomp-repair rule `float_counter_do_while_as_pretest_while` (#6403) does it from either form.

Failed experiments that would otherwise be repeated:

None of the 414 children the library offered at 30 improved on it.

What is controlled evidence and what is one function:

One function. The dumps are of its two spellings; no smaller test case was made. It needs the outer loop: that is the
pass that sees the entry copy.
