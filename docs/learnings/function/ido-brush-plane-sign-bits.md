---
title: IDO 7.1 brush plane loader with typed disk and runtime records
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-29
---

A 95-instruction N64 brush plane loader reads 20-byte disk records and
allocates twice the plane count in an equally sized runtime layout. The
layouts share the float normal and distance fields. The disk record's type
is a word, while the runtime record stores the type and normal sign mask
in adjacent byte fields.

The raw draft scored 2895 on MIPS II and 1210 on MIPS I. A typed candidate
used unsigned `length / sizeof(*input)` and `count * 2 * sizeof(*output)`
for the record count and allocation. The target's three-axis loop compared
each converted float to `0.0f` and published the converted normal in the
floating-point branch delay slot. The C computes the comparison, writes the
normal, and updates the mask on the negative branch. The distance and type
conversions then run in order. After both record cursors advance, assignments
to the prior output record emit byte stores at offsets `-4` and `-3`, with the
sign mask store in the outer loop's branch delay slot.

The typed candidate scored 0 locally under the stated MIPS I profile. An exact
compiler trial and the ordinary app save both verified all 95 instructions.
The measured result is for the complete rewrite of this one function. The
contribution of each expression or declaration was not measured in isolation.
