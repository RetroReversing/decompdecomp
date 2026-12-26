---
title: Three set-up functions of one sound file, from their matched neighbours' inlines (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

No inline assembly, volatile or dead code.

- **Sound set-up, 188 instructions, 2520 -> 0.** The same constant loaded again for each of two byte stores around calls (`addiu $v0, $zero, 0x7; sb;
  jal; ..; addiu $v0, $zero, 0x7; sb`) where ours keeps it in a saved register: an inlined setter given constants, whose `if (v != 0)` folds away and
  leaves a label that ends cse's block. Two matched neighbours held the setter, called with variables; its parameters are `s32` here (`u8` gives 40).
  A word stored by name and passed by address through one saved register is the first member of a record. Two calls given neighbouring ROM segments,
  `f(A, B); f(B, C);`, build B's address twice: the end of one and the start of the next were two symbols. The match writes the first as A plus the
  segment's size, which links to the same address (decomp-repair #6748).
- **Sound-slot allocator, 144 instructions, 3778 -> 0.** `static inline u16` finder (free slot, else the same sound, else the lowest handle), one
  result local set in both arms (`return i;` inside it scored far worse), then an inline start function given the slot and the two frame bytes: `lbu $s0; lbu
  $s1` before a later call means they were evaluated as arguments. Its `return slot;` inside `if (id != 0)` with `return 0xFFFF;` last gives the
  `beql` slots; the early return first gives 500 (decomp-repair #6752).
- **Table loader, 41 instructions, 2819 -> 0.** A global pointer read both through a held address (`lw $v0, 0x0($a2)`) and by name (`lui; lw %lo`)
  after each store: a one-member record with a pointer to it taken *after* the loader's call (before it, 642). As a scalar its value is kept over
  stores through `p + K`. m2c also lost the forwarded first parameter of the first call (decomp-repair #6737).
