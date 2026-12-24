---
title: A dead early copy of a later shift, under the same test, keeps a parameter's move back into $a0
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 52-instruction allocator in an N64 game, SN GCC 2.8.1 (the function had a KMC per-function profile). It zeroes a
halfword and, if a `u16` count is not zero, switches on a two-bit flag field (0 and 1 allocate, anything else clears).
The target reloads the object with `addu $a0, $s1, $zero` before the first call although `$a0` still holds it, and its
tree is `beq 1; slti 2; beql; bnel`.

The source change, and the measured result before and after (scores, the judge used):

- KMC draft saved as best: 1235. The kept closer attempt under SN 2.8.1: 465.
- The switch written as a ladder (`if (v != 1) { if (v < 2) { if (v == 0) .. } goto none; } ..`): 100, the one
  differing row being the missing move.
- `if (n != 0) { size = n << 9; }` right after `n = count;`, with `size = n << 9;` computed again in case 1: 0
  (app judge, source and profile saved with `suggest`). The exact source sent is a
  `switch ((u16) flags(obj, 0x18))` with `case 0:`, `case 1:` and `case 2: default:`. The dead copy is removed but
  leaves the label that makes jump2 keep the move (docs/learnings/finding/param-recopy-needs-a-label.md).

Failed experiments that would otherwise be repeated:

- `do { } while (0)` around the store or before the block: 100 or 205.
- The library's `param_copy_label_guard` child (`if (obj != 0) n = *(s32 *)obj;`) restores the missing row but moves
  the prologue's saves: 90.
- An empty `if (n != 0) { }` or `if (obj != 0 && n != 0) { }`: 100.
- A switch with only `case 0:`, `case 1:` and `default:`: the `slti` and one branch go (670 with the guard).

What is controlled evidence and what is one function:

One function. Scaffolding: the dead early shift (a dead `size = *(s32 *)obj;` under the same test is exact too) and
the empty `case 2:`. The decomp-repair rule `guarded_shift_computed_before_store` writes the early copy.
