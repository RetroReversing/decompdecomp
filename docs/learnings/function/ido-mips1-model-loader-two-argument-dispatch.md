---
title: IDO MIPS I matches two-argument model dispatch with a live scratch register
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-29
---

A 49-instruction N64 model loader returns an already loaded model when its
cache state permits it. The remaining path selects one of two loaders by
reading a resource table member. The target copies the selected index into
`$a2` in the first switch branch delay slot. One handler then builds `$a1`
from `$a2 + 1` in its call delay slot.

The draft scored 1825 under the project's MIPS II profile and 1415 under a
historical MIPS I probe. Typed model, cache, and resource records, explicit
early returns, and a two-case switch scored 410 under MIPS I. The typed
candidate still passed the resource index as a third argument in both calls.
It emitted two extra moves and used `$a3` for the intermediate value.

The matched loader bodies take two arguments. Declaring those signatures
and removing the duplicate third expressions restored the target's `$a2`
intermediate and reduced the score from 410 to 0 under the same profile.
The app verified all 49 instructions and applied MIPS I to this function.
The 410 and zero pair isolates the prototype and call argument corrections
from the typed record and control flow rewrite.
