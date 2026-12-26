---
title: IDO 5.3 changes later pointer registers when the first call reads its parameter in a loop scope
kind: function
compiler: IDO 5.3
evidence: observation
date: 2026-12-26
---

A 70-instruction N64 transform helper calls numeric functions four
times with the same float parameter, stores the converted results,
then performs two 0x80-byte aggregate copies. The target reloads two
pointer arguments after the last call and puts them in different
registers from the saved C. The copy operations and their order
already matched. The nine remaining rows all differed only in
registers.

Wrapping the first call-result assignment in `do { ... } while (0)`
changed the registers chosen after the later call. The wrapper
executes that assignment once. This was the only edit in the
`parameter_read_scope` child from the existing repair family.
The judge recorded **45 → 0** under unchanged
`ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.

The saved source had already corrected two store destinations inherited
from a similar matched helper, bringing the score from 105 to 45.
Changing the pointer declarations or the aggregate view preserved 45
without the wrapper. These are measured code-generation effects for
one function. The exact C retains that scope around the first
assignment.
