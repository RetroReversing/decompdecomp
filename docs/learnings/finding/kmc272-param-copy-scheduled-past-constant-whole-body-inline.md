---
title: A kept parameter's copy scheduled past a constant in the prologue is fixed by a static inline body
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a scaled rotation matrix `f(f32 *m, f32 angle, f32
scale)`, 172 instructions, every row right except the prologue: the target has `mtc1 $a2, $f22` before `mtc1 $zero, $f6`, ours
after it, and `addiu $sp` one place away.

The source change, and the measured result before and after (scores, the judge used): the whole body moved into a `static
inline` with the same parameters, which the function calls: 265 -> 0 (isolated judge, then the app).

Why (sched.c, `schedule_block`, read in the dumps of the version at 265): before reload the scheduler leaves the parameter copies
at the head of the first block alone, but only up to the first note. `angle` is used once, so combine merges its copy into the
use and leaves a deleted-insn note between the copies of `m` and `scale`. The copy of `scale` is then scheduled like anything
else; it makes a register live, gets the highest priority and lands last in the block, behind the loop's 0.0f. The second
scheduler breaks its tie by that order. The inlined version's dumps were not read: that it avoids this is inferred from the score.

Failed experiments that would otherwise be repeated: about 30 spellings, none below 265. Parameters stepped in place, a local for
either parameter, declaration and operand order, `register`, a parameter reused for a result, a helper for the angle alone or for
the scaled results; `do { } while (0)` round the first statement 865, round the rest 440.

What is controlled evidence and what is one function: one function; the mechanism of the wrong order is from the compiler's dump.
A sign to look for: only prologue rows differ, and a parameter before the misplaced one is used exactly once. A JSON rule can't
write it yet (it needs the function's own name); the request is on the repair list.
