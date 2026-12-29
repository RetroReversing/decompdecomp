---
title: IDO MIPS I matches BSP traversal with the point first in each dot product term
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-29
---

A 36-instruction N64 routine descends a BSP tree until the current node
reports leaf contents. At each internal node it subtracts the plane
threshold from a point/normal dot product and selects a child based on
the sign. The original public WinQuake implementation identifies the loop
shape. [WinQuake `Mod_PointInLeaf`](https://github.com/id-Software/Quake/blob/master/WinQuake/model.c#L74-L101)

The historical draft scored 2230 under the project's MIPS II profile and
1220 in a MIPS I diagnostic. Typed model, node, and plane records with an
early leaf return recovered the loop and reduced the MIPS I score to 45.
Writing the sum in X, Y, Z source order recovered four load offsets and
the final add order, leaving score 10. Writing the Z product with the
point operand first swapped the remaining two load registers and reached
score 0. The app confirmed all 36 instructions and applied MIPS I to this
function.

The 45, 10, and 0 scores use the same profile. The final two measurements
isolate the Z operands within the typed expression. Individual record and
control-flow changes were measured together.
