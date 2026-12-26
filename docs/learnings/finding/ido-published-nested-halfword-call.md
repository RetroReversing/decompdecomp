---
title: IDO forwards a published pointer into a halfword call argument
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-26
---

Two 24-instruction N64 wrappers publish a child pointer from a root record to a global, then call a helper with two halfwords. The target reads the first halfword through the root and subtracts one in the call delay slot. It reads the second halfword through the just-published child. The inherited draft looked up the wrong field through the root and passed the address of the global as the second argument. Its saved score was 135.

The exact source assigns the child pointer to the global, then uses that global as the base of the second argument's field read. The compiler materializes the global's address with `lui` and `addiu`, stores through it, and forwards the child pointer from its existing register to the `lhu`. The following helpers keep their separate calls and read the root again after the intervening call. Both wrappers scored 0 under their existing compiler profile.

Using a local child pointer for that field read after assigning the global scored 295 in one wrapper. Caching the root as well scored 280. Reading the field through the published global scored 0 with either root spelling. The first callee's second argument matched with both word and unsigned halfword declarations because the value already comes from an unsigned halfword load.
