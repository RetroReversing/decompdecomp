---
title: A state reset whose flag tests are a u8 inline predicate, one of them drafted as a plain bit test
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

A 125-instruction reset tests two bits of one flag word. Both tests make 0 or 1 in `$v0`, mask it with `andi 0xFF` and test
again; the second has the other polarity (`bnez; li $v0, 1; move $v0, $zero`), and the draft had lost its flag.

Source change and judge scores (saved best 1335):

- `static inline u8 hasFlag(s32 f) { if (G & f) { return 1; } return 0; }` for both tests, and each clear a compound
  assignment on the global (`G &= ~0x20;`): 200
- a stray argument dropped from a call whose matched C takes none: 0

Failed: the predicate returning `s8` (410), the clears staged in a local with the predicate reading the global (270).
From the saved best the library's families reach 400 (`masked_flag_u8_inline_predicate`, `split_read_modify_write`,
`callee_arity_trim`); the first of them now takes the plain test as well, which is 0 (decomp-repair #6608).
