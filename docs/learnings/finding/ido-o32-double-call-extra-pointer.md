---
title: IDO O32 double arguments obscure a live integer register
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-26
---

A 50-instruction N64 math wrapper calls a helper with two leading doubles, two word arguments sourced from halfword loads, and a final double. The first pair travels in the FPU argument registers. The target stores the two words at outgoing offsets `0x10` and `0x14`, followed by the last double at `0x18`. The callee reads its inputs at the corresponding offsets after accounting for its own frame.

The draft passed an extra pointer between the leading doubles and the two word arguments. That pointer was live across the call and was used by the next callee. Removing its actual and formal from the first call restored the target's outgoing slots and reduced the app score from 272 to 2. The rule-generated candidate independently scored 2. The remaining two rows adjust the total frame by `0x50` instead of `0x48`. All actual stack accesses match.

Separating the nested calls into statements with double result locals, using direct double dereferences, declaring the halfword formals narrowly, or changing the pointer local's type or register qualification all scored 2. The same candidate also scored 2 in IDO 7.1 with MIPS I or IDO 5.3 with `-O3`. Adding `-g3` scored 272. A bounded run of the existing frame-related repairs found no improvement.
