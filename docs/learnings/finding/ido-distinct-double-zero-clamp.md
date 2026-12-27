---
title: IDO materializes a new double zero for a later clamp
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
---

A 59-instruction N64 state update tests the sign of a double, uses its magnitude to decrease a second double, and clamps that field at zero. The target materializes zero in one FPU pair for the sign test and in a second pair for the clamp comparison and store. Spelling all three literals as `0.0` caused IDO to share the value and shift the allocation of the other floating-point registers.

Correcting the final helper's first argument from an integer bit pattern to the float supplied by the target reduced the score from 1495 to 730. A local pointer shared by the flags load and conditional store reduced it to 700. Keeping `0.0` in the sign test and using `0.0f` for the clamp comparison and its store scored 0. IDO promotes the later literals to the same double zero and materializes a separate pair. The existing [early-return case](../function/ido53-distinct-double-zero-return.md) shows the same behavior when the later zero is returned.

The type mix worked in each of ten probes that used `0.0f`, integer zero, or an explicit conversion of integer zero on one side of the two uses. Assigning the same double zero to a shared local scored 730 before the flags-pointer change. A sign test initialized by a union scored 1587. Two independently generated forms scored 0, including the three-rule sequence from the saved source.
