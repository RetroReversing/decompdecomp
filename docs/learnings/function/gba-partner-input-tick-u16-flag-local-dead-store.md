---
title: A bit-field's old value in a u16 local with a dead store after the bit-field store swaps two registers
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 337-instruction GBA movement tick, `old_agbcc -mthumb-interwork -O2`, listed as two instructions until its extent was
corrected. Its matched neighbour is nearly the same routine, so the C was adapted from that one.

The source change, and the measured result before and after (scores, the judge used):

The app's judge gave 30, then 0; the first score is the standalone judge's.

- The neighbour's C with its own differences written in: 4250. A mask chosen by a flag (`x & (flag ? 4 : 2)`) written as an
  inline with one `return x & 4;` or `return x & 2;` per arm (the target loads `x` in each arm), and the last test turned
  round (`if (v <= f) v = 0; else ...`): 30.
- Six register rows left, all in `if (dir == flag) ...; else o->dirBit = dir ^ one;` with `u8 one = 1`: the byte that
  holds the bit had r6 and the constant r5, the target the other way round. `u16 dir` for `u32 dir`, and a dead
  `dir = one;` right after the bit-field store: 0.

Failed experiments that would otherwise be repeated:

- The `u16` local without the dead store: 205. The dead store with the `u32` local: 30. (468 spellings were tried.)
- The byte in a local of its own with shifts and masks for the bit-field: 250 at best. `fence_solver.py`: no plan better.

What is controlled evidence and what is one function:

One function. Why the pair swaps the two registers was not read in the allocator's dump.
