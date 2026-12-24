---
title: A later constant store with its own li while a saved register holds it, and a flag compare on $zero (SN 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 317-instruction state handler in an N64 game, `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float
-mfp32` (its single-precision values use even FP registers only; the range's recorded profile says `-mfp64`). Two word
stores of 1 share a saved register; a third, later halfword store of 1 has `addiu $v0, $zero, 1; sh $v0` of its own.
It also has the 8-byte record slots of an inlined list insert, and `== 2` tests through an inline helper (`xori`).

The source change, and the measured result before and after (scores, the judge used):

App judge, each row the score with only that edit left out (all together 0):

- The two earlier stores take an `s16` local set to 1 before the loop ahead of them (literals: 270 and 345; an `s32`
  local: 230), and before the third store stands a conditional with a dead assignment,
  `if (target != 0) { bound = 0; }` (without it 470; with neither edit 165). Flow deletes the assignment and jump2 the
  branch, but the label is still there when `reload_cse_regs` runs, which forgets register values only at a label, so
  the `li` is not rewritten as a move from the saved register.
- `f = D != 0;` after `f = 0;` compiles to `sltu $v1, $v1, $v0`; through a byte local (`u8 t = D != 0; f = t;`) it
  stays `sltu $v1, $zero, $v0` (5). decomp-repair rule `nonzero_flag_narrow_stage`.
- `d = v + 0xA - rand(..);` (310) is `d = v - (rand(..) - 0xA);`. Rule `addend_call_difference_regroup`.

Failed experiments that would otherwise be repeated:

- A `do { } while (0)` instead of the dead conditional gives `move $v0, $s2` (200).
- An empty body, a fresh never-read local or an empty inline call in the conditional: cse removes the branch (470).
- Compiler flags (`-fno-cse-follow-jumps`, `-fforce-mem`, `-fno-thread-jumps`, `-O3`) left the rows as they were.

What is controlled evidence and what is one function:

One function. The `reload_cse_regs` reason is read from the gcc 2.8.1 source (reload1.c); no SN compiler dump was
read. The original source behind the dead conditional is unknown.
