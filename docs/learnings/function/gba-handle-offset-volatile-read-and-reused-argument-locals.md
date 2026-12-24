---
title: gba handle offset volatile read and reused argument locals
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 68-instruction GBA sprite spawner: a four-pass loop calls `spriteCreateAt(id, x, y)` with x/y from a table at a
constant address plus signed offsets, stores the `u16` handle, resolves it against the word at 0x03000000, ORs
0x20 into a sprite flag byte and copies an animation id. `old_agbcc -mthumb-interwork -O2`, the app's judge.

The source change, and the measured result before and after (scores, the judge used):

- m2c draft 1610 (`prove_chain --families all` took it to 790). A typed rewrite: 435; with the resolve seeding its
  result (`Ent *r = (Ent *)h; if (h) r = *h + base;`): 245.
- The constant and both sprite-pointer reads held in locals that are set more than once, so they are global
  pseudos and the handle keeps r0: `y` (also the third call argument) holds the first sprite pointer, `x` the
  0x20 and then the second pointer: 80.
- The third argument written `y = (u16)(...)` in the call, for the table load's order: 20.
- The offset read volatile, `*(volatile u16 *)h + base` (in an inline helper or in the body): 0. The non-volatile
  read is folded into the add and takes a reload register, which moves the id test's register too.
  decomp-repair `thumb_handle_offset_volatile_read` (#5334) makes this edit when the resolve is in the body.

Failed experiments that would otherwise be repeated:

Resolve spellings (one variable or two, `u32`, address-taking helper, dead bit 16 test), one-shot-loop weight
ladders and bit-field spellings of the flag all stayed at 245 or worse. At 20, `prove_chain --families all` found
nothing.

What is controlled evidence and what is one function:

One function. The volatile qualifier and the reused locals are scaffolding the match relies on.
