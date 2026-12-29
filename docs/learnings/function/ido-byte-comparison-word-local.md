---
title: IDO selects a different comparison register for a widened byte local
kind: function
compiler: IDO 7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-29
---

A 15-instruction N64 string comparator loaded two unsigned bytes and tested the left byte twice. The draft's
explicit backedge scored 230. Reconstructing the backedge as a tail call to the same function, after advancing the
byte pointers, scored 15. The two early returns and the fallthrough epilogue matched.

Under the same IDO 7.1 profile, changing only the local initialized by the unsigned byte load from `u8` to `s32`
moved the load and both comparisons from `$v1` to `$v0`. The load remained `lbu`, every opcode stayed the same,
and the application verified a linked score of zero. The expression already yields a value from 0 to 255, and
the local is only compared, so the wider local preserves the loaded value and its promoted comparison semantics.

With the narrow declaration, returning the local on the branch where it is known to be zero scored 20. It retained
the three register differences and introduced a move from the local into the return register. The declaration
comparison isolates the register effect for this function. IDO's reason for choosing the register was not traced.
