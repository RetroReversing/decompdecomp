---
title: IDO 5.3 materializes a fresh double zero for a float zero literal
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-27
---

A 31-instruction N64 geometry helper returns zero for a nonpositive double
input, otherwise running a square-root iteration. Its return type was already
correct. On the early path, the target emits `mtc1 $zero, $f1`,
`mtc1 $zero, $f0`, then `jr $ra` with a `nop` delay slot. With a
`return 0.0;` literal, the compiler instead reuses the zero from the preceding
double comparison and moves it to the return pair in the delay slot.

Writing `return 0.0f;` in the double-returning function scored 0 from 400 on
the linked judge. The float zero converts exactly to the same double zero.
Writing `return (f64)0;` also scored 0. Assigning the double literal to a local,
staging the comparison constants, or respelling the iteration left the
baseline at 400. The stock repair search reached 185 through
`lost_double_literal`, which changed the comparison threshold and was unsuitable for this function.

This is one verified case under the stated profile. The
`ido_distinct_double_zero_return` rule preserves the function signature and
comparison and changes only the early return literal when the target shows
a separate materialization of both lanes.
