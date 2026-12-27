---
title: IDO keeps a rounded product in the incoming float parameter
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
families: float_parameter_reduced_before_division
---

A 70-instruction N64 effect updater clamps a float angle, multiplies it by a double scale factor, rounds to single precision, divides by a float, and promotes the quotient for the next double multiply. The target puts the first rounded result back into the incoming angle's floating-point register. Its four output products follow the call to compute a shared factor.

Writing the scale and casts in the call's argument scored 100. Assigning the explicitly narrowed double product to the existing float angle parameter before the remaining operations scored 0. The twenty differing register rows disappeared, including the register sequence in the four products after the call. The app independently saved the match, and the extended parameter-before-division rule generated a byte-identical candidate.

Using a fresh float local for the same product scored 100. Typed input and output fields, a ternary for the signed-magnitude test, and either the verified double pi symbol or its exact literal also tied 100 without in-place staging. Keeping the same casts preserves the order of rounding in each tested form. This is measured evidence from one function.
