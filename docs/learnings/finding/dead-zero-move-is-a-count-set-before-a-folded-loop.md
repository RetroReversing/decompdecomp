---
title: A dead zero move and orphan 8-byte frame slots are a counter whose tests combine folded, not a frame pad
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 23-instruction N64 function that, when its argument is not zero, stores three constants to consecutive records of a
halfword table, calls `f(3, 0, 0)` and then a second function. KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`, the
profile unchanged. The saved best (360) had the frame right through an unused `volatile u64 scratch[2]`. The target has
`move $v1, $zero` in the first branch's slot, never read again; 16 frame bytes nobody touches; and `li $a0, 3; move $a1,
$zero` above the first store while `move $a2, $zero` stays in the `jal` slot.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge`, then the app's own verdict (0):

| edit | score |
| --- | --- |
| plain stores, no pad | 364 |
| `T[n++].id = K;` three times and `f(n, 0, 0)`, `s16 n = 0;` | 364 |
| and a zero-trip loop before them, `for (i = 0; i < n; i++) { ... }`, `n` set inside the guard | 125 |
| and `n = 0;` moved above the guard | 65 |
| and an arm nothing reaches after the loop, `if (n != 0) { g(0, 10); return; }` | 5 |
| the arm stores a constant and then `n` before its call | 0 |

Why, from the pass dumps and the published 2.7.2 source:

- cse folds the loop's copied entry test and keeps the loop's exit label, so `n` is unknown after it. combine then folds
  the extension of `n` through its nonzero bits (its only live set is 0) and leaves `(use (reg n))` at the label. That
  use keeps the set: the dead move. Each later `n++` index leaves another orphan use, and reload gives each a slot.
- A test of `n` after that label is folded by combine too, after flow counted the register sets. A call in the arm makes
  `$a1` a register set twice, so sched.c's `birthing_insn_p` no longer lifts its set towards the call: it goes to the
  top of the block, as `$a0`'s does. jump2 deletes the arm afterwards.
- A constant's `$v0` live together with `n` in the arm is what moves `n` to `$v1`.

So an argument set early in a block, beside another set late, says that register is set twice in the function as flow
saw it, even when the final code sets it once.

Failed experiments that would otherwise be repeated:

- `s32`, `u16` and `u8` counters with the same loop (364 or worse); constant subscripts with the loop (304 to 364).
- The dead arm without the loop (364), and with `n` live across its call (406: `n` goes to `$s0`).
- `do { } while (0)`, `break` and `return` loops around the stores (424 or worse); a call in the zero-trip loop's own body
  (65: flow deletes it before it counts sets).

What is controlled evidence and what is one function:

One function. The arm is scaffolding: the target proves that a path with a call of two or more arguments was folded away
there, not what it did.
