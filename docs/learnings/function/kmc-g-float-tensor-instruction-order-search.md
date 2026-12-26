---
title: a large straight-line float function: name, inline and order its products by the target's instruction order (KMC GCC 2.7.2 -g)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-26
---

What the function looked like: 156 instructions, one basic block, no loops or branches: `mul.s`, `add.s` and one `sub.s`
building the nine entries of a symmetric 3x3 matrix in a stack `f32 m[9]`, then one call. All six saved float registers
are used, two inputs live in `$v0`/`$v1` and are copied to float registers at each use (`mtc1`), and one product is spilled.
Those are only what running out of float registers looks like: no source oddity makes them.

The source change, and the measured result (app judge, function's own profile `-O2`, then `-O2 -g`):

- Saved best 5223 without `-g`; another agent's 2458 with `-g`, whose products were associated differently from the
  target's. A plain typed rewrite with the target's association scored 7053 with `-g` and already had every operation and
  operand order: only `sched1`'s order and the registers that follow from it were wrong.
- The order was fixed by choosing which subexpressions are named locals and which are written out again at each use (CSE
  merges the repeats), the order of the statements, and one local set twice (`zz`, first the z term, then the off-diagonal
  factor). With the instruction order right every register and the spill came out right by themselves: 260.
- The 260 was four multiply `nop`s, which source lines place. `add.s` directly followed by `mul.s` in the target means both
  come from one line: three pairs of statements joined on one line. `add.s; nop; mul.s` means two lines: the sum of two
  products split into two statements. 260 -> 100 -> 0.

How the order was found: the target's and the candidate's instructions were value-numbered (each register replaced by the
expression it holds), and simulated annealing over naming, statement order and local reuse minimised the number of
inversions between the two orders, compiling with cc1 alone. The first six runs of 9,000 compiles gave one candidate with
4 inversions; one of the twelve full runs restarted from it was exact. Repair list: `value_order_anneal`.

Failed experiments that would otherwise be repeated: about 30,000 spellings climbed on the judge's score stopped at 2458
(earlier agents). The score is misleading here: a candidate 4 inversions from the target still had 76 of 107 compiler
instructions differing.

What is controlled evidence and what is one function: the final source is exact in the app's judge. That `sched1`'s
tie-breaking by original order and its boost for registers set once (`birthing_insn_p`) are why naming and reuse matter is
read from the compiler's source, not isolated by a test. One function so far.
