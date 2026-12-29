---
title: IDO 7.1 fills a model loader backedge delay slot with the previous record store
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-29
---

A 105-instruction brush submodel loader for N64 converts bounds, plane-tree
heads, and face indices from disk records into an array of 64-byte records.
The raw draft scored 5108 on MIPS II and 763 with MIPS I. Typed records and
ordinary indexed inner loops reduced it to 405 with MIPS I. All three
mismatches were in the last store and the two cursor increments at the outer
loop's branch.

Writing the face count to the current record before advancing the pointers
left `sw $v0, 0x3c($s4)` before the branch and put the output cursor increment
in the branch delay slot. Keeping the conversion result in a scalar, advancing
both cursors, and assigning it to `output[-1].numfaces` instead produced the
same destination address through `sw $v0, -4($s4)`. IDO put that store in the
branch delay slot, with both cursor increments before the branch. The local
judge, exact compiler trial, and ordinary app save each verified score 0.

This is a one-function observation under the stated profile. The adjacent
vertex loader also matched a final field store through the advanced cursor.
Both stores target the prior record already visited in the same iteration.
