---
title: A saved global's old value minus its new one, subtracted in the saved register
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 70-instruction N64 function keeps a `u16` global's old value in `$s0` across an `if`/`else if`/`else` that sets the global
(two arms by a call), then stores old minus new to a halfword member. A long search had left it at 10, two register rows at the end:
the target has `subu $s0, $s0, $v0; sh $s0`, ours `subu $v0, $s0, $v0; sh $v0`.

| source | score |
|---|---|
| `t = G; a = p->x; F &= M; ... p->d = (s16) (t - G);` | 10 |
| the same start, `t -= G; p->d = t;` at the end (`t` as `u16`, `s16` or `s32`; also `p->d = t -= G;`) | 270 |
| `a = p->x; F &= M; t = G; ... t -= G; p->d = t;` | 0 (the app's judge) |

Rule: a result computed in the register of a saved local is that local assigned again (`t -= G`). It fixes the subtraction but makes `t` a
pseudo set twice, and the first scheduler moves only a single-set pseudo's load down to its use (`sched.c`, `birthing_insn_p`
asks for one set): the load of `G` rises to the head of its block, above the `lui`/`lw` of the pointer that the target
loads first. Moving the load below the other assignments of its run (here last of three) gives the target's order. Of
the six orders of those three lines only that one is exact; the type of `t` changes nothing. So when an in-place edit
fixes the register rows and costs order rows elsewhere, keep it and grid the order of the lines around the local's
first assignment.

Failed: 272 scored children of the library's families and 53 merged pairs of the best eight gave 10 or worse.
decomp-repair rule `saved_global_difference_in_place` offers both halves as one child (10 -> 0). One function so far.
