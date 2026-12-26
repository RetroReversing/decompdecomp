---
title: IDO forwards a copied halfword into the next call
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-26
---

A 57-instruction record initializer copied a byte into a destination
halfword, wrote three independent constants, and passed the copied value to
a call with a 16-bit mask. The target used the same loaded register in the
halfword store and the call's delay-slot mask.

At claim time the active profile was already IDO 5.3
`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.
The saved source scored 585 and omitted the target's sentinel store. An
alternate with that store remeasured at 100. The existing
`local_weight_ladder` and `same_line_store_reverse` repairs reached 65 by
fencing the byte copy and grouping three disjoint constant stores. IDO's
allocation listing put the fenced byte in `$v1` and its conversion in
`$v0`. The target read the byte into the scratch register `$t8`.

Writing the byte directly into the halfword before the three constant
stores, then reading that same halfword as the call argument, scored 20.
IDO forwarded the already stored value with no additional load. The only
remaining difference was that the constant halfword and the nonzero byte
used one another's registers. Putting the halfword sentinel, zero byte
and one byte on separate source lines in that order gave 0. The app
confirmed identical bytes with the profile above. Alternate constant
producer locals kept 20, and adding `-g3` to the earlier 65-point source
scored 930.

The combined rule `copy_byte_then_read_halfword_argument` preserves the
single source read and checks the destination intervals before moving the
stores. It uses the target's shared copied-value register and the three
constant store offsets as evidence for the rewrite.
