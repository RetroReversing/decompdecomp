---
title: IDO MIPS I matches a three-axis bounds loop with typed array members
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-29
---

A 30-instruction N64 bounds test checks three axes. On each axis it returns
zero if either interval lies beyond the margin on the other interval. The
target has two independently scheduled `c.lt.s` early returns and walks both
bounds records while counting a twelve-byte span in four-byte steps.

The historical draft scored 715 under the project's MIPS II profile and the
app's historical MIPS I probe measured 60. The draft used explicit byte
cursors and a `goto`. Declaring the minima and maxima as separate arrays
within typed records and writing a counted axis loop scored 0 under MIPS I.
The two early returns and the order of the floating-point expressions were
preserved. The compiler derived the four-byte steps from the array indices.
The linked judge and the app verified the exact instructions. The app
applied the MIPS I profile to this function.

The historical profile probe and the exact result establish two successful
steps for this case. The individual source edits within the typed loop were
measured together.
