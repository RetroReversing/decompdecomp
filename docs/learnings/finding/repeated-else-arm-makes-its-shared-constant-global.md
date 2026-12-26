---
title: An else arm written twice makes the constant both copies share a global pseudo, and leaves no compare
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function looked like: a 119-instruction N64 spawn function with `if (p == 1) { .. } else { .. }`. The else arm
stores 0, 180.0f, 0 and three members of a table row (the first and third negated), then stores 90.0f if an index is 8.
The target loads `li.s $f3` (180), then the row as `lwc1 $f0`, `$f2`, `$f1`, then the two `sw $zero`, the two `neg.s`,
and the four `swc1` in offset order. The saved best was at 20 with `swc1 $f3, 0x1C` and `swc1 $f0, 0x24` exchanged.

The source change: the else arm as `else if (p == 2) { S } else { S }`, where S sets a float local both copies share to the
constant, reads the row through a pointer that is not const into locals of its own block, then does the stores. 20 -> 0 (the
app's judge). Nothing else of the best has to change. decomp-repair rule `repeated_else_arm_row_values` does it in one child.

What decides it:
- Row loads that all stand above the `sw $zero` pairs say the table is not const at those reads. A load from a const
  table has no dependence on the stores and sinks between them. The first arm does sink one, so it reads the const table.
- With the reads and the constant in locals, everything matched but `$f2`/`$f3`: in the `.sched` order the constant lived 6
  insns and the middle member 7, two references each, so local-alloc served the constant first. A constant set in two
  blocks is not local: global-alloc gives it what the block's locals leave.
- The local can't be shared with the later 90.0f store: that makes the arm exact (5 left) but puts 90.0f in `$f3`.
- The jump pass after reload joins the copies from the end and drops the test, so the output shows neither. Which test the
  original had can't be read from the bytes: `p` alone and `p == 2` both give 0, `index` and `index == 6` do not.

Failed experiments: all 720 orders of the arm's six stores with literals, 6,622 random orders with locals, inline setters,
C++ operators and constructors, `do { } while (0)` round every range, pointers and copies between the constant and the
loads. The arm repeated without the locals stays at 20, the locals without the repeat at 15 (20 with address reads), both
with const reads 445.

Every literal of the ROM written for a raw-address read costs 300 in the diff until the function is exact, so the literal
form read 1815 when only 15 was left: compare after taking that away.

What is one function and what is controlled: one function, each part judged alone and together.
