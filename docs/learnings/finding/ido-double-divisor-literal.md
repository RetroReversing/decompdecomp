---
title: IDO keeps double division when an integer divisor is promoted
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
---

A 32-instruction N64 math wrapper computes a double result with a four-double helper under a nonzero guard, then divides it by four. The target loads the two words for double `4.0` and emits `div.d` in the branch delay slot. Writing the source divisor as `4.0` leads IDO to multiply by the reciprocal and score 560. Writing `4` yields the target instructions and score 0. The ordinary arithmetic conversion promotes the integer to the same double value.

An explicit double cast of `4`, `4U`, `4.0f`, a shift expression yielding four, an enum constant, and a local initialized with the cast all scored 0 with the same helper, expression and guard. This is a controlled double-precision instance of the IDO divisor-spelling behavior also observed for single precision.
