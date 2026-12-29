---
title: Seven overlay functions of a racing game written once from the target, and the last edits they needed (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

Seven functions of 129 to 210 instructions whose saved bests were m2c drafts at 2100 to 10690: a view's display-list
setup, a rotated sprite quad, a grid drawer with a load tile per cell, a button mask reader, an alert state machine, the
race clock and a finish handler. Each was written once from the target: a record for each stride, the game's state as one
global record, `for` loops, and `{ Gfx *g = cursor++; g->w0 = a; g->w1 = b; }` for each packet with the SDK macros'
shifts and masks.

The source change, and the measured result before and after (scores, the judge used):

Judged with `fast_judge.py`, confirmed by `compile_and_diff`. Exact at the first compile: the view setup (2100), the
button reader (7185) and the finish handler (10690). The others needed one edit each:
- Sprite quad (2724, first compile 840 -> 0): the two `sw` to the display-list cursor stood right after the packets where
  the target has them among the third vertex's `sh`. The position parameter was an `s16 *`, whose reads may alias the
  cursor; as a record (`pos->x`) they can't, and the stores sink. decomp-repair `typed_record_loops` does it.
- Grid drawer (5110, first compile 705 -> 0): the cell diagonally after this one is `v[(y + 1) * w + (x + 1)]`. As
  `... + 1 + x` 705, `... + x + 1` 200, `x + (y + 1) * w + 1` 205, `&v[(y + 1) * w + 1] + x` 615. New rule
  `next_row_next_column_index_grouped`.
- Race clock (7680, first compile 500 -> 0): the test of one global member and its later `sw $zero` were `lui`/`%lo` where
  the target has `-0x5c($s0)`. Clearing it after the `clock = end - 150;` store instead of before gives both: the order
  of two stores in the arm decides how the load above them is addressed. `independent_statement_swap` finds it.
- Alert state machine (3875, first compile 620 -> 0): constant arguments are unions by value
  (docs/learnings/finding/kmc-constant-stack-arguments-union-by-value.md).

Failed experiments that would otherwise be repeated:

- Sprite quad: vertices through an `s16 *` 840, a fresh vertex pointer for each corner 1240, the two packets through one
  pointer 845.
- Race clock: the member as unsigned, the test without `!= 0`, nested `if`s, the comparison turned round: all 500.
- A `u64` member must keep its 8-byte alignment in the state record, so the slot array starts 4 bytes before its first
  used member.

What is controlled evidence and what is one function:

The last edits are controlled within each function. The aliasing explanation of the sprite quad is a hypothesis from the
rows (the compiler's dumps were not read).
