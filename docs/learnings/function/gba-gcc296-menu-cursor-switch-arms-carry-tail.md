---
title: A menu cursor move, 447 instructions of switches, from a plain draft to exact
kind: function
compiler: camelot-gcc GCC 2.96 -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a D-pad handler: a direction from a key mask, a move table read `T[cur][dir]`, a jump table over nine negative entries, two nested pairs of
switches, four history words reset to -1, a second jump table and the store back. `-O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks`.

The source change, and the measured result before and after (scores, the judge used): 43690 (saved best) -> 0, recorded by the app for this function only. Scores of the isolated judge under those flags, unless marked:

- The listing prints the jump tables and the cases behind them as bytes. Decoding them and writing each case as a plain `if`/`else`: 16350.
- The record's pointer as an `extern` pointer, not a cast literal address (`*(T **)0x03001C3C`), which gcse hoists differently: 7895, and
  100 under GCC 3.0, where the 100 was one alignment halfword at the end of the extent. So this plain C is the original's.
- Under 2.96, a copy of the statement after the switch in the arms that pick a constant
  (docs/learnings/finding/gcc296-thumb-if-conversion-moves-constant-arms.md): 160 with the halfword.
- The move table read with the cell's number in a local, `i = cur * 4 + dir; v = T[0][i];`, which puts the address load after the sum: 100.
- The halfword split off the extent: 0.

Failed experiments that would otherwise be repeated: `*(T[cur] + dir)` and casts of the table to a flat pointer put the load right but swap the operands (`ldr r0, [r3, r2]`, 105).
Duplicating the tail in both arms of every case left two equal arms (`movs r0, #0x2c`) merged into the earlier one, not the later (1190).

What is controlled evidence and what is one function: one function. The unrelocated copy of it in the ROM's second half has the same bytes, so its jump tables still name the first
copy's addresses, and the same C scores 1 there: no C linked at the copy's own address can match. Rules: decomp-repair
`thumb_switch_constant_arms_carry_tail` and `thumb_table_row_cell_index_local` take the plain draft from 7795 to 0.
