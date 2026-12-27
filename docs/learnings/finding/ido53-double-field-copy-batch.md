---
title: IDO 5.3 batches three direct double member copies
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

The target copies three double fields to three disjoint fields of the same
record. It reads each source field as two adjacent words in a paired FPU
register, completing all six loads before the first store.

With the record and both table layouts held fixed, three direct typed
assignments reduced the app judge score from 60 to 0. The 60-point version
first assigned each source to an explicit double local, then assigned all
three locals to their destination fields. IDO scheduled the direct
assignments into the target's load/store sequence.

Separate float-word lvalues obscured the double fields in the inherited draft,
which scored 820. Changing the branch-local input lifetime, restating the
halfword argument mask, or spelling the table offset as a base displacement
left the staged variant at 60. This was tested on one function.
