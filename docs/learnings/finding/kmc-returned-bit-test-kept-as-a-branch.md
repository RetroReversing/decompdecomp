---
title: a returned one-bit test kept as a branch, and the arm that stands before a guard's fall-through (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

Five 8-instruction N64 flag getters, one file, that return whether one bit of a global word is set. The target keeps a
branch: `andi $v0, $v0, M; bnez $v0; li $v0, 1; move $v0, $zero; jr $ra`, the `li` in the slot. m2c drafts
`v = 1; if (!(G & M)) { v = 0; } return v;`, which GCC turns into a branchless `andi; sltu`.

A sixth function of the game, 29 instructions, sets a byte from a clamped `s16` parameter. The code for `arg <= 0` stands
between the two parts of the `arg > 0` path: `blez; lbu; beqz; .. j; <the zero store> j; <the clamp>`.

The source change, and the measured result before and after (scores, the judge used):

- Getters: the masked word and the answer share one local, with a return in each arm,
  `t = G & M; if (t) { t = 1; return t; } t = 0; return t;`: 500 -> 0 (`fast_judge.py`, then the app's judge), all five.
  A `static inline u8` predicate (`if (G & m) return 1; return 0;`) called in the getter's return is also exact, so the
  bytes don't say which one the game had.
- Clamp: `if (a > 0) { if (D) { X; return; } } else { ZERO; return; } CLAMP`, the outer test's other arm before the
  inner guard's fall-through: 495 -> 0. So is the ladder `if (a > 0 && D) X; else if (a <= 0) ZERO; else CLAMP`.

Failed experiments that would otherwise be repeated (the getters):

- `if (G & M) return 1; return 0;` (either polarity, `u8`, `s32` or pointer result, a `goto`, a `switch`, a one-bit
  field, `== M` in the test): 500, `andi; sltu`. `? 1 : 0`, `&& 1` and `== M` returned: 710, `srl; andi 1`. A `u8` flag local: 950.
- One local for both with a single `return t;` after the if/else: 300 (`bnel` with the `li` in its slot, no
  `move $v0, $zero`). The return in each arm is what the last 300 needed.

What is controlled evidence and what is one function:

The five getters differ only in the mask, so they are one case of the shape; the clamp is one function. Why the shared
local with two returns escapes the branchless form was not traced in the compiler's dumps.

decomp-repair: `mask_test_local_is_returned_flag` (new) and a third site of `if_tail_else_return_split`.
