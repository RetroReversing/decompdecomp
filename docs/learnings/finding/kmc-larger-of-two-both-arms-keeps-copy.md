---
title: the larger of two values keeps a register copy when both arms set it
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the case looked like: the larger of three record members in a 28-instruction function, `lw $v0; lw $a0; move $v1, $v0; slt $v0, $v1, $a0; bnel $v0, $zero; move $v1, $a0`. The draft loads the first member straight into `$v1`, with no `move`: one missing instruction and one register row.

The source change (isolated judge, then the app): `v = p->b; if (v < a) { v = a; }` to `if (p->b < a) { v = a; } else { v = p->b; }`: 105 -> 0. The first member read once into a local of its own, with the same two arms, is exact too.

Why, from the pass dumps: the jump pass after cse turns the two arms back into a start and a guarded overwrite, and puts the start's copy between the compare and the branch. The load's register is then read by the compare and by the copy, so combine keeps the copy. A start written in the C stands before the compare, and the load goes straight into it.

Failed experiments that would otherwise be repeated: a temporary for the first member copied to the result before the test (105), `MAX(a, b)` as `(a) > (b) ? (a) : (b)` in one or two steps (105), the `<` form of that macro on the members (540), an inline function returning the larger (105 to 540), reordered loads (105).

One function; decomp-repair rule `extreme_start_copy_into_else_arm` makes the change.
