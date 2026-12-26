---
title: IDO menu renderer recovers its fifth argument using the outgoing stack store
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-26
---

An N64 game menu wrapper loaded one word and two signed halfwords from an
eight-byte record and called a renderer. The fitted source took four arguments
at that call site. The target stored its fifth literal at `0x10($sp)` and moved
the fourth into `$a3` in the delay slot.

Restoring the fifth literal and declaring the five-argument call improved
204 to 0 under the active IDO 5.3 MIPS I profile. Direct accesses to the
fields of a flat typed array or a typed row of three also scored 0. The row
shape and the word/halfword layout agree with matched neighboring source.
The app verified linked byte equality for the typed row candidate across
all 23 instructions.

Factoring the row address into a local gave 845. A local for the unshifted
table base and current column, with the row displacement left in the
subscript, scored 270 whether written on the same line as the call or on
its own line. The source needed no extra locals to preserve the target's
index calculation before frame setup. These comparisons are controls on this
one caller.
