---
title: `lwl; lwr; lh` then `swl; swr; sh` through one address register is a three-halfword record assignment (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 10-instruction N64 leaf copies a global's six bytes to its argument and ends with the argument in `$v0`:
`move $v0, $a0`, one `lui; addiu` of the global, `lwl`/`lwr`, `lh` at 4, `swl`/`swr`, `sh`. A caller passes the address of a
frame buffer.

The source is one assignment of `typedef struct { s16 x, y, z; } T;`. Both `T f(void) { return G; }` (the hidden result pointer)
and `T *f(T *o) { *o = G; return o; }` are exact at the first compile; the bytes can't tell them apart, and the pointer form was
submitted because the matched caller declares a pointer parameter.

Measured (app's judge in isolation, then the app: 0):

- m2c's draft (`M2C_UNALIGNED32`, an undefined macro): 2020
- a packed one-word record copied, then the halfword through a local: 305. The halfword gets a `lui; lh` of its own after the
  word's stores; 15 attempts and `prove_chain` (235) stayed there
- the record assignment: 0

decomp-repair rule `halfword_triple_word_and_half_copy_record` writes it from both forms (305 -> 0; the draft 2020 -> 130, then
`void_parameter_return` -> 0).
