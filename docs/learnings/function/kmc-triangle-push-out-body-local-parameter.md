---
title: A parameter's register copy that sits late in the entry block was a body local set from the parameter
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 177-instruction N64 function that pushes a point out of a triangle's three open edges, one block per edge. The saved best
was an m2c draft at 2993. Written once from the target with records (three `{f32 x, y, z}` frame vectors, the triangle's
vertices as vectors and its edge normals as x/z pairs), it scored 515 at the first compile. Two edits finished it:

- **515 -> 290: one declaration per block.** The distance `d` was one local set in all three blocks. A variable living in
  several blocks is left to global allocation and got `$f6`; the target has it in `$f0`, the call's result register.
  Declared inside each block it is allocated there. (`d = f(..); d = r - d;` changed nothing; `+=` in two steps for the
  sums scored 2410.)
- **290 -> 0: `tri = arg1;` in the body.** The only rows left were the prologue: the target has `sw $ra; sw $s2; sw $s1; sw $s0`
  in order and `move $s0, $a1` after the second `cvt.s.w`, ours saved `$s0` and copied `$a1` first. A parameter's own copy is
  the first insn of the function. Every insn of the block has priority 1 in the second scheduler, so ties go by position and that
  copy is launched last, which puts it at the top. A local set from the parameter is a later insn and stays down.
  Its place among the first statements made no difference (all four tried are 0).

From the typed C the library gets there alone: `prove_chain --families all` takes 515 -> 225 (`entry_parameter_copy`) -> 0
(`local_web_split`). What it does not do yet is reach the typed form from m2c's draft (repair list 1798255438-778a).

A third function of the same session, two segment-against-circle tests with the nearer hit picked (235 instructions, 1620 -> 0),
gave one more float detail: the target's `bc1t` with the first value's `mov.s` in its slot is
`if (!(a < b)) t = b; else t = a;`. `if (a < b) t = a; else t = b;` gives `bc1f` and the moves exchanged (420), as does the
ternary; a preset `t = a;` is worse (1310). `selected_value_tail_into_arms` makes that step. Its draft also passed a stale
`$a3` argument in front of the float the callee takes there: dropping it, with the callee's real prototype, was 1620 -> 515
by itself (repair list 1798255438-e664).

The app verified the linked bytes of both functions. Scores for the other rows are the isolated judge's. The scheduler reading comes
from the candidate's dump (`passes.py --sched-verbose`), not from a trace of the original.
