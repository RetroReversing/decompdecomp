---
title: IDO 5.3 register allocation after two pointer stores and readbacks
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

A 39-instruction selection update follows a linked record chain. It
writes two successive pointers to a global, then reads an unsigned byte
from the second pointer. The target stores each pointer and reuses the
stored register for the next read. It reloads the destination state
pointer and the selected byte after updating the selection.

With the helper prototypes verified, keeping two typed pointer locals
cost 105 in the application judge. Writing both pointers to the global
and naming the global for the reads that follow scored 5. The compiler
emitted the two stores in order and kept the pointer values in
registers. A repeated cursor local scored 100, and taking a byte
member's address in a separate cursor scored 465.

The single remaining difference was operand order on the equality
branch. Holding the zero-extended byte in an `s32` local instead of a
`u8` that was immediately promoted produced a linked byte match.
`u32` also matched. Comparing the field directly scored 5. The
library's existing `narrow_widening` family generated the exact
child from the 5-point typed source.

These scores compare one function under a fixed compiler profile. The
two stores, final byte read, and branch semantics were checked against
the linked target.
