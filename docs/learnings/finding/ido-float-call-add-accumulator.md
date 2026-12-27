---
title: IDO stages a compound float update across an inner call
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
---

A 65-instruction N64 angle update takes two single-precision values, computes a scaled trigonometric correction, and passes the corrected first parameter as a double to a final helper. The target reloads the incoming parameter early and re-spills it before the trigonometric call. After the call, it reloads the parameter and uses it as both the first source and destination of `add.s`.

Correcting the inner helper to its matched unary prototype preserved the starting score of 645. Expressing the final update as a separate `+=` on the incoming float before converting it to double scored 0. The compound assignment inside the final call's argument also scored 0. A separate plain assignment reproduced the two stack accesses but reversed the source operands of `add.s`, scoring 5. Updating a new float local instead scored 658.

The exact source preserves single-precision addition before the widening conversion. The extra stack store belongs to the incoming parameter and can be identified by tracing its existing argument home and the load back from the same offset after the inner call.
