---
title: IDO 5.3 signed halfword casts after double division
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

Two signed halfword locals receive differences between signed halfword
coordinates and quotients converted from double to signed word. Each target
sequence uses `cvt.w.d`, `mfc1`, `subu`, and `sh`. Once the divider and
call signatures were verified, the target and candidate both had 65
instructions. The application judge scored the 18 remaining register
differences at 90.

Changing `result = base - (s32)(value / divisor);` to
`result = base - (s16)(s32)(value / divisor);` for the first difference
alone scored 50. Changing the second alone scored 80. Casting both gave a
linked byte match at score 0 with the same instruction count. Under the
target compiler's signed narrowing, the explicit cast leaves the low 16
bits written to each local unchanged.

Using `u16` for the second intermediate on its own scored 90. An array
readback and an explicit local divisor each scored 90. Swapping the
local declarations scored 110, and staging base coordinates in locals
scored 130.

These are controlled source comparisons within one function at a fixed
profile. The first altered register assignment occurred at the second
base-coordinate load, before the floating-point conversions. The match
establishes the source change and resulting register allocation for
this function.
