---
title: IDO 5.3 keeps a bounded halfword index stride in one register
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

A 17-instruction table accessor decrements its signed halfword argument,
narrows it back to a signed halfword, and maps values outside 0 through
7 to slot zero. It returns the base plus the slot times 1008 bytes. The
target subtracts before the signed halfword conversion. It uses the
same temporary through the left shift by six, subtraction of the slot,
and left shift by four that computes the byte offset.

The application's saved score was 50. Removing the unsigned pre-cast
from `(s16)((u16) index - 1)` while retaining the final signed halfword
cast reduced it to 20. The signed subtraction is representable as a
word for every signed halfword input. On the target compiler, both
spellings produce the same low halfword, including the wrapped result
for the smallest input.

The 20-point candidate computed `(index * 63) << 4`. It used a second
register for the last shift, which also shifted the table base to the
next register. Using `index * 0x3F0` gave a linked byte match at score
0. Taking the address of an element in a typed array with 1008-byte
rows also matched. Staging the two operations as separate assignments
to one offset local remained 20. Spelling out the intermediate shift
and subtraction scored 25.

These scores compare one function at a fixed compiler profile. The
clamps and the pointer return were verified from the target and its
callers.
