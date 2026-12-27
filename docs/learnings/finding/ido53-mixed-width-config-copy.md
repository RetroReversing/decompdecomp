---
title: IDO 5.3 can schedule an early halfword member copy into a call delay slot
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

A record initializer copies a pointer and an unsigned halfword from one
configuration. The target loads the halfword soon after the pointer
transfer, initializes several other members and stores the halfword in
the following call's delay slot.

On fixed typed input, the app judge scored the direct halfword copy at the
end of the initializer 1430. Loading it into a temporary just after the
pointer copy while preserving the late destination assignment scored 120.
Writing the whole halfword copy immediately after the pointer copy scored
0. IDO retained the delayed output store and produced the target register
allocation. The intervening assignments were to disjoint entry members.

Changing the entry address from typed array indexing to a byte offset did
not change the late-copy or temporary variants. This is a comparison on
one function and one compiler profile.
