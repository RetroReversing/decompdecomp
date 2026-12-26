---
title: IDO keeps a halfword update in its register when staged as a signed word
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-26
---

A 34-instruction N64 state initializer publishes a child pointer, reads a signed halfword through that child, adds a constant, and stores the result to a signed halfword in the parent. The target uses the same register for the `lh`, `addiu` and `sh`. It also keeps the child's global address in a register while publishing the pointer.

The initial draft passed the registers used for the adjusted halfword and global address as extra operands to a later call. The callee overwrites both registers before using them, so the matching C passes just the first argument. With that correction, using a local child pointer scored 820. Reading through the published global and assigning the sum directly to the destination halfword scored 65. Staging the value in a signed halfword local scored 45.

Staging the same sum in an `s32` local before assigning it to the halfword field produced the target's in-place addition and register allocation. The app score improved from 245 to 0 with the same compiler and flags. The final assignment remains the narrowing point.
