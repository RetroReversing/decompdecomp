---
title: A counter read back after its store with nothing using it: not reachable in plain C
kind: experiment
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

An N64 thread that waits on a message queue and switches on the message (72 instructions), 830 at best, not matched. Two signs together:

- `lw; addiu; sw G; lui; j; lw $v0, %lo(G)($v0)`: the counter is loaded again after its store and the result is never read. flow.c
  (`insn_dead_p`) deletes such a load unless the memory is volatile, and cse would have used the stored register.
- `beq $v1, $s3, L; nop` with `sb $zero, 0($s1)` first at L: ours is `beql` with the store in its slot. reorg.c does not move a volatile
  reference there. The flag's address also stays in a register for its one use, which combine folds for a plain byte.

They point at a counter and a flag shared between threads and declared `volatile`. Nothing here was submitted with `volatile` on RAM.

**Plain C tried** (about 750 spellings, isolated judge): signed and unsigned bytes, arrays, one record for the flags and the counter (1145), `++`,
`+= 1`, `for` and `while`, `break` and `continue`: 1120 to 1226. Best 830: the flag's pointer set before the loop and again after the receive, and
the cases in the target's body order.
