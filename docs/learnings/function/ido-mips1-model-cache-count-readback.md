---
title: IDO MIPS I matches a model cache scan with a live global count
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-29
---

A 49-instruction N64 model cache lookup walks a table of model pointers.
It compares names, adds an allocation on a miss, and returns the selected
entry. The target keeps the address of the table count across the compare
call and reloads the count on both exit paths from that call. It uses the
reloaded count to decide whether the lookup can reuse an entry.

The draft captured its count before the walk and reused that initial value
for the miss test. It scored 1627 under the project's MIPS II profile and
1267 in a historical MIPS I diagnostic. The verified source uses a `for`
loop that advances an index and a typed model pointer-table cursor. The
loop bound and miss test read the global count, and the compare and copy
calls use their observed signatures. The model record types the name and
load-state members and preserves the allocation size.

The linked judge and the app measured 0 for the complete source under
MIPS I. The app applied MIPS I to this function. The source changes were
measured together.
