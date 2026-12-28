---
title: agbcc makes a loop's guard and hoists its bound and masked value itself, so named locals for them swap registers
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

A GBA search over an edge list, 144 instructions, agbcc `-mthumb-interwork -O2`. The best scored 35 with seven register
rows, all at the loop's entry: the count (`ldr r0, [r0, #8]; cmp sl, r0; bge`, ours in r1), the mask `movs r5, #0xc; ands
r3, r5` before the loop (ours r0) and a stack halfword compared in the loop (`ldr r1, [sp]`, ours r5). The two values were
spilled right after the guard (`str r3, [sp, #0xc]; str r0, [sp, #8]`).

The best named what the compiler had made: `n = head->count; if (i < n) { v = f & k; copy = n; while (i < copy) {..== v..} }`
with `k = 0xC` in a local at the top. Written where they are used, `while (i < G->head->count) { .. == (f & 0xC) .. }`
(or the plain `for`), agbcc copies the entry test and moves the load and the mask out of the loop itself: 35 -> 0 (the
app's judge). A `str` of the bound and of an `ands` result between a guard's `bge` and the loop is the sign of it.

Every part alone is no better or worse, which is why the search stopped there: only the bound 35, only the literal mask 215,
only the masked value 235, bound and value with the mask still in a local 807. `prove_chain --families all --combine 8` stayed
at 35 at its 400-variant cap. The register solver (`fence_solver.py`) found no plan: the values themselves were wrong.
Keeping the flags parameter as `u16` instead of a `u32` local set from it cost 1350 in the typed rewrite: the masked tests
were then folded together.

The scores are of one function. The rewrite is decomp-repair's rule `thumb_guarded_loop_hoisted_bound_and_value_inline`
(RetroReversing/decomp-repair #7803), which takes the best to 0 from its `while` and from its `do { } while` spelling.
