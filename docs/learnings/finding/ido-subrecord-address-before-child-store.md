---
title: IDO forwards a child store when the owner subrecord address is staged first
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
---

A 20-instruction N64 state transition publishes an owner's child pointer, copies a table pointer from the owner's selection subrecord into the child, and sets the next callback. The target derives the subrecord address from the same loaded owner used to read the child. It materializes that address before publishing the child and reads the table after the publication.

With typed fields, binding the subrecord address just after the child assignment scored 295. Binding that address immediately before the child assignment scored 0. The table read, child member store, and callback store remain in order. Using the subrecord member directly scored 275. Holding the child in a local or combining its global assignment into the field store each scored 455.

The only source statement moved between the 295 and 0 candidates takes an address. Both candidates store the same fields in the same order. This isolates how staged addressing influences IDO's allocation and scheduling.
