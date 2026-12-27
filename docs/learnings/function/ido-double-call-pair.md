---
title: IDO stages adjacent float reads before a four-double call
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
families: [ido_adjacent_float_arguments_double_locals]
---

A 51-instruction N64 interpolation wrapper loads two adjacent `f32` table
entries, calls a four-`f64` interpolator, and scales the result. On the
active profile the saved source scored **455**. Correcting the recovered
call signature and using `10.0` as the divisor and `10.0f` as the final
argument scored **425**. The fourth formal promotes the exact float value
to double. Reversing which occurrence used the suffix also scored **425**.
Using two literals of the same source type scored **1045**. IDO 7.1
`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`
gave the same scores for the literal and table-addressing controls.

Widening the two table values into separate `f64` locals before passing
them as the first two arguments scored **425 → 0** on IDO 5.3 and was
verified byte for byte in the app. The target loads the two table floats
before the `mtc1` pair for the constant and writes part of that constant
to the stack after the two `cvt.d.s` instructions. The inline reads
schedule those instructions differently.

Pointer and index expressions tied at **425**, including explicit
argument casts. Register-qualified parameters also tied. The probes with
a volatile sample parameter scored **685**. Adding `-g3`, `-O1` or
`-O3` to the active profile gave **725**, **1538** and **2240**.

The [JSON rule](https://github.com/RetroReversing/decomp-repair/pull/7553) stages the adjacent pointer subscripts for a verified
four-double prototype when the target has the observed load, conversion
and call sequence. Its generated candidate also scored **0**. A
mismatched prototype and nonadjacent subscripts produced no child.
This is a controlled rewrite on one function.
