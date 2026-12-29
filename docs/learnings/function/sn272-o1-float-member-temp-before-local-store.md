---
title: A float member value held in a temporary ahead of a local's store (SN GCC 2.7.2 -O1)
kind: function
compiler: SN GCC 2.7.2 build 0004 -G0 -mips3 -O1 -mgas -meb -mhard-float
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:
func_80103524 of South Park: Chef's Luv Shack (N64), 56 instructions: a loop that projects points, two float
members divided by a third, each scaled, offset and stored. The compiler map named other builds for the area; this
function alone was exact under SN GCC 2.7.2 (0004) -G0 -mips3 -O1 -mgas -meb -mhard-float, applied to it only.

The source change, and the measured result before and after (scores, the judge used):
The app's judge. With the draft's else arm storing `M2C_FIELD(p, f32 *, 4) = EXPR;` then
`M2C_FIELD(p, f32 *, 8) = v;` (both in doubled one-shot loops): 20, the target storing `v` first.
The value put in a temporary inside the doubled loop, then the store of `v`, then the store of the temporary: 0.
decomp-repair rule `float_member_value_temp_before_local_store` (#8135) makes that child.

Failed experiments that would otherwise be repeated:
The two statements swapped: 120 (60 with the loop on the computed one). The temporary with no one-shot loop: 60,
wherever it was declared.

What is controlled evidence and what is one function:
One function. The same saved source under the function's earlier KMC GCC profile scored 590.
