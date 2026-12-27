---
title: IDO 5.3 temporary allocation after masking a bounded byte store
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

A 56-instruction selection update holds a loop result in a word local.
The loop produces a value in 0 through 15. One exit path conditionally
stores the value in a byte table, and the function can also read the
table. The 50-point candidate used `$t0` for the table index reloaded
from the stack just before the byte store. The target used `$t1`.
All subsequent scratch registers in the differing rows were similarly
shifted by one.

Changing the stored expression from `value` to `value & 0xFF` gave a
linked byte match. The stored byte and the returned word were unchanged.
The compiler emitted the same instruction count and reused the
existing loop value for the byte store, with the register rotation
corrected.

A halfword conversion to `u16` and a conversion through `u8` to `s8`
also matched. A plain `u8` conversion on the store tied at 50.
Restating the four-bit mask at the store scored 215, and using an
explicit unsigned narrow conversion at the first loop assignment scored
45. Source spelling affected temporary allocation under the fixed IDO
profile. The measured result covers one function.
