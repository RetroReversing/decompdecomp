---
title: IDO 5.3 frame homes for staged double geometry arguments
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

A 62-instruction geometry update converts a float field to a double
scale, computes a delta, normalizes an angle using half that delta,
and passes the normalized angle to a helper with two double outputs.
It applies the two outputs to the position and calls the normalizer
again with the full delta.

The target has a 0x50-byte frame. It saves the delta at stack offset
0x40 and passes output pointers at 0x28 and 0x20. The typed three-local
candidate used a 0x40-byte frame and scored 165. Staging the converted
scale, half-delta product, and first normalizer result in three
additional double locals produced the target frame size and both
output homes. That candidate scored 4, with only the delta spill and
reload offsets differing.

Declaring the scale before the delta, followed by the half product,
normalizer result and two outputs, gave a linked byte match at score
0. Staging the complete intermediate angle in place of the half product
also matched with the corresponding declaration order. Staging only
the scale scored 15. Grouping the output values into a two-double array
with two staged inputs scored 9.

Both void and double-return spellings produced the same linked bytes.
The target leaves the final callee's result in the floating-point
return register, and no direct callers were identified. The verified
match retained the saved void signature.

These are controlled comparisons under one profile. All six locals
carry values used by the function.
