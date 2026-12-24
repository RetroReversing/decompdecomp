---
title: A dead movs r7,#0 in agbcc output is a hoisted byte zero that reload evicted
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 100-instruction GBA loop that frees list entries. Before the loop the target has `movs r7, #0` and `movs r6, #0`;
`r6` is stored in the loop and `r7` is never read. The draft had only one zero.

The rule, from the compiler's source and an instrumented build that printed the reload registers:

- `r7` is the Thumb frame pointer. The second `life_analysis` treats it as always live, so a dead constant load into
  `r7` is not deleted. A dead load into any other register is.
- The loop used the zero in a way only `combine` folds: `*p = (*p | 0x3F) | z`, with `z` known to be zero. `loop.c` had
  already moved it out of the loop. Global allocation gave it `r7`, reload needed `r7` and moved the value to `ip`, and
  the load for `mov ip, r7` stayed behind when the `mov` was deleted.
- The zero has to be a byte. A word zero is found again in the loop counter's `movs r4, #0` (`find_equiv_reg` compares
  modes) and nothing is left. `loop.c` also merges two equal hoisted constants unless the first is narrower.

The source change (local judge; the last one exact in the app too): plain resolves with one word zero 1100, faithful
typed handles 240, the byte zero 90, one do-while(0) around the last loop, found by `fence_solver.py`, 0.

    struct { u8 v; } __attribute__((packed)) s; s.v = 0;
    do { zz = 0; } while (0);
    *p = (*p | 0x3F) | s.v;
    *slot = (Item *)zz;

The packed one-member struct keeps the local in byte mode; a plain `u8` local is widened to a word. The fence round
`zz` makes it a user variable that `loop.c` finds worth moving.

What is controlled evidence and what is one function:

One exact function. The original most likely had some other expression that folded late.
