---
title: Initialize the loop count before the selected table cursor
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-27
---

A 99-instruction N64 menu renderer copies two tables of label indices into
its frame. The larger table has seven entries, emitted as one word and a
three-byte tail using `lwr` and `swr`. The other table has four entries. The
same menu-mode predicate selects the local table and sets the corresponding
inclusive loop bound in the menu initializer.

Restoring both typed table copies, the 24-byte label-row stride, and the
selected and unselected draw calls reduced the saved score from 7577 to
165. Holding the chosen array in a local and then assigning it to the loop
cursor reached 42. Placing the live counter declaration before the
aggregates matched both stack addresses and brought the score to 40.

The last eight instruction differences swapped the count and byte cursor
registers. Initializing the count to zero before assigning the cursor gave
the target's allocation: the count is cleared before the entry branch, and
the cursor move occupies the delay slot. Separate statements and a
count-first comma expression in the `for` initializer both reached exact
linked bytes. The cursor-first comma expression retained the 40-point gap.

The extended `for_init_to_run_start` rule recognizes the independent
single-cursor assignment when that machine sequence is present, and its
generated child independently scored 0.
