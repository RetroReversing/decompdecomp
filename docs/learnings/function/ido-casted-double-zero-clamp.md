---
title: An IDO double clamp can use a float literal to select a distinct zero register
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-27
---

In a 127-instruction N64 motion update, the last arm stores a binary64
decrement, reads the field back, and clamps a negative value to positive
zero. The compare is an ordered strict less-than. The target constructs
the double zero in the primary floating return register pair, while the
draft's literals put it in the first floating argument register pair.

Changing both literals in that comparison and its clamp store from
`0.0` to `0.0f` changed those five register references and brought score
25 to 0. The comparison still promotes the constant exactly to binary64,
and the store still writes the same positive double zero. The arithmetic,
readback, and NaN behavior are identical. This checks the casted-pointer
field form of the distinct double-zero clamp.

An independent control with integer zero and earlier temporary locals
scoped to their first arm also scored 0. Scoping alone, reversing the
ordered comparison, and using a local pointer to the clamp field each
tied at 25. Naming the subtraction result before its store altered wider
scheduling, scoring 1110.
