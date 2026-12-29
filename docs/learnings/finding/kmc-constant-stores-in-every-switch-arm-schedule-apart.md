---
title: literal stores written in every switch arm come back as one tail that is scheduled on its own
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A 1,005-instruction N64 record filler. A six-arm `switch` fills a sound array; two more elements get the same literals
whatever the arm. The target has those two stores once, after the join, but not mixed with the stores that follow.

The source change, and the measured result before and after (scores, the judge used):

Write the two stores at the end of every arm (here inside the macro the arms use). jump2 cross-jumps the equal tails
into one copy that begins at its own label, so sched2 sees a block boundary there. With only this undone (the stores
once after the switch), fast_judge: 120 -> 0. decomp-repair's rule `constant_stores_after_switch_into_every_arm`.

In the same function, `Wheel *wheel = &car->wheels[i];` declared in each of three sibling loops had to be one
function-level `Wheel *wheel;`: 285 -> 0 with only this undone. The block locals got `v0`, the shared one `a0`.
Rule `sibling_loop_pointer_one_function_local`.

Failed experiments that would otherwise be repeated:

String literals for the file names shift the alignment of the jump table in `.rodata`; the existing string symbols,
declared `extern char D_X[];`, do not.

What is controlled evidence and what is one function:

Both steps are controlled on one function, each undone alone.
