---
title: A four-byte copy from a global goes through its address only when the record is halfword aligned
kind: finding
compiler: KMC GCC 2.7.2 (gcc-2.7.2-kmc) -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function looked like: a 120-instruction N64 initialiser that copies four bytes of a global string into each
record of a table with an unaligned load and store.

Why: `output_block_move` (mips.c) loads the symbol's address into a register when the bytes to copy are more than
twice the alignment. With alignment 2, four bytes are not more, so the symbol stays in the memory operand
(`lui $at` forms); with alignment 1 they are.

Measured (fast_judge; the last also by the app's compile_and_diff): a packed word 2455; a record of four bytes,
`memcpy` or `strcpy` 505; an assignment of `typedef struct { u16 a; u16 b; } B4;` 0.

Library rule: `global_word_copy_halfword_pair`.
