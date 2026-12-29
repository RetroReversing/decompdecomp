---
title: Two constant stack arguments set up first, each in its own register, are unions passed by value (KMC GCC 2.7.2)
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A text call with six arguments, the last two a colour word and `0xFF`. The target sets the colour up before anything
else of the call (`lui $a0, 0xAF20; ori $a0, $a0, 0x20ff; lw $v0, 0xb0($s0); ...; li $v1, 0xff; sw $a0, 0x10($sp);
sw $v1, 0x14($sp); lw $a0, 0xc08($v0)`): two registers, both stores late. Written as plain words, the colour comes after
the other loads, is stored at once, and its register is used again for `0xFF`. Every other caller of the same function
in the game shows the same two registers, so it is the callee's parameter type, not the function's locals.

The source change, and the measured result before and after (scores, the judge used):

`typedef union { u32 v; u8 b[4]; } Color;`, `void f(s32, void *, s32, s32, Color, Color);` and the call
`f(id, text, 300, y, (Color) 0xAF2020FFU, (Color) 0xFFU)`: 620 -> 0 with `fast_judge.py`, then `compile_and_diff`. The
cast to a union is GNU C and needs the constant to have the member's exact type, hence the `U`. decomp-repair rule
`constant_stack_words_union_by_value` makes the edit from the plain call (its child is exact).

Failed experiments that would otherwise be repeated:

- The colour, or both constants, in locals; `u8` for the last parameter; no prototype; the colour built from bytes or by
  a static inline helper; one-word records as compound literals: all 620.
- One two-word record by value from a local 1020, two words of a local record 740; the call in a static inline helper 385;
  one `u64` constant 205 (both registers are there, but after the first argument's load), 375 with that load in a local.
- `prove_chain.py --families all`: 500 after 400 judged variants.

What is controlled evidence and what is one function:

The rows are controlled on one function (only the argument types change). Why GCC keeps the two values in registers of
their own is not traced; the reading that a union cast is expanded into a register before the arguments is a hypothesis.
