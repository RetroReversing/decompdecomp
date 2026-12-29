---
title: Thumb switch over scattered codes - neighbouring values that do the same keep an arm each
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A GBA function (256 instructions) that compares a password word with 19 codes in a balanced `cmp; beq; bgt` tree, sets a
row and a column, then makes three calls with table reads. The saved bests were flat `goto` trees (2355 and 2505; the
2355 one had lost a constant and was wrong C).

The source change, scored by the app's judge (0) and `fast_judge.py`:

- A plain `switch` with one arm a value, in the order of the target's blocks. Two neighbouring values that reach the
  same block but are tested apart (`cmp 0xB89F; beq` as a pivot, and `0xB89E` elsewhere in the tree) are two arms with
  the same body, not `case A: case B:`. Grouped 5070, separate 3415 (what is left is after the switch).
- Table and record addresses in pointer locals, and an index constant added in a statement of its own (`i = row + 0x168;`):
  otherwise the constant folds into the symbol. 3415 -> 90.
- `f(&p[2], t[row + (i = col + 0x27)][G].w);`: the first argument's address before the index term. 90 -> 60.
- `p += 5; n = G; t += 60; f(p, t[0][n].w);` for the last call: 60 -> 0.

Failed: the last call as `t[60][G]`, `(*(t += 60))[G]`, `G[t[60]]` or a byte cast sum: all the same instructions (60).
`n = G` with the table stepped but not the record pointer: 80. old_agbcc: 670 where agbcc gives 90.

decomp-repair #7924: rules `thumb_index_term_set_inside_subscript`, `thumb_call_pointer_and_table_stepped_first`, and
`case_group_first_label_split` on ARM too. The flat goto tree itself is on the repair list (`goto_ladder_switch`).

Controlled: each step above was undone alone. That agbcc gives adjacent cases with one label a single range node is read
from the output here, not traced in its source.
