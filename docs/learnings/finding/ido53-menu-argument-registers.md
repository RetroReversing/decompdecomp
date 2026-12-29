---
title: IDO 5.3 stages shifted menu cursor arguments through temporaries
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-29
---

A Quake N64 menu renderer ends by deriving the cursor position and
frame from two global words and passing them to a draw call. The
target loads the words into argument registers, performs the shifts
and mask in temporary registers, then writes the final sums back
into the argument registers.

The draft scored 330 with IDO 7.1 MIPS II and 55 with MIPS I. The
existing `global_masked_step_tested` family reduced the MIPS I score
to 25 by decrementing a global directly and testing the updated
value. Every remaining difference was in the five register operands
used to assemble the last draw call's two arguments.

Staged locals scored 45, commuted sums 25, shifting before masking
365, and adding `-g3` 85. Keeping the 25-point C and changing only
the compiler to IDO 5.3 scored 0. The app rejudged and saved that
source and per-function profile.

This confirms a version-dependent allocation difference for one
function and complements the
[non-in-place shift finding](ido53-non-inplace-shift-and-compare-zero-trap.md).
