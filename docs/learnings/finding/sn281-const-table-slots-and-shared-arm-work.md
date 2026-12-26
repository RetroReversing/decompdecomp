---
title: Four small signs in SN GCC 2.8.1: a frame store after a table read, a constant in a NULL test's slot, a jump into the other arm, a cursor on a record's last float
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: eight functions of one N64 game (74 to 200
instructions), saved bests between 270 and 350, all matched in the app the same day under the profile above.

The source change, and the measured result before and after (scores, the judge used): isolated judge for the single
edits, the app's judge for the final sources. The 620 holds 300 for one float literal
(its real distance is 320), and the 180 leaves the same charge out.

| Sign in the target | Source | score |
|---|---|---|
| the prologue's `sw $ra` in the first branch's slot, or just before the first `jal`, after a table read; ours has it above the read | the table is ROM data: `extern const Row T[];`, read as `T[i].f` | 270 -> 0 (124 instructions), 270 -> 0 with the jump table's labels (200 instructions) |
| three members copied x, y, z but stored x, z, y before the `mtc1` of a table's byte, and frame stores sitting between a table index's `lbu` and its shifts | the table is `extern const Row T[];` and the copies are in plain x, y, z order. const alone made the tuned best worse (382 -> 544): the statement order had to be redone with it | 382 -> 0 (183 instructions, with -ffast-math) |
| `beqz $type, NEXT; li $a1, 1` where ours has `beql $type, NEXT; move $s0, $s1` and the `li` one branch later | `found = 1;` is a statement before `if (obj->type != NULL)`, not the initialiser of an inline predicate called inside it | 620 -> 0 (129 instructions) |
| `beq x, y, RETURN; (slot); j INTO_THE_OTHER_ARM; nop` | the work is written in both arms, `if (A) { if (x != y) { WORK return 1; } } else if (C) { WORK return 1; } return 0;` | 350 -> 0 (74 instructions) |
| a loop reading `-8($s0)`, `-4($s0)`, `0($s0)` after `addiu $s0, $v1, 0x2C` | the cursor is the record's start and the reads are members at 0x24, 0x28, 0x2C | 180 -> 0 with the next row (91 instructions) |
| a call's `lui $a2, 0x4000` scheduled among the argument vector's loads | the argument is the float `2.0f`, not the word `0x40000000` | as above |
| a halfword at a raw address loaded early for a table index | `extern const s16 D_2120E0;` with its store first and the call's stray second argument dropped | 335 -> 0 (120 instructions) |

Why: a read of a const object has no dependence on any store, so the second scheduler may put a frame store after it.
A `const` in a cast at the read did not do it (270 stayed), only the declaration with the read as a subscript. The second row is
reorg.c's order of work: an instruction of the branch's own block fills the slot first, and only without one does
it copy from the branch's target and make the branch likely.

Failed experiments that would otherwise be repeated: for the shared work, a `goto` into the arm, a joined `||` test and
`A ? x != y : C` with the work once all gave 1333 (983 for the ternary tested for false with an early `return 0;`). The predicate kept as a helper with `found` as a parameter set before the
test stays at 620. Opening the biased cursor's fences without moving it to the record's start is 2040, a saved register
more.

A best can score well and be wrong: the 350 returned 0 where the target runs the work, and three of the eight had wrong
`switch` labels (at 300, twice, nothing else differed; at 270 the const table did too; see
score-one-is-wrong-case-labels.md).

What is controlled evidence and what is one function: the const table is three functions; every other row is one function.
The compiler's reasons are read from GCC's public source, not traced in SN's build.

Library: decomp-repair rules `const_extern_read_table` (its record-table site), `else_if_work_shared_by_first_arm`,
`biased_float_cursor_from_record_base` and `record_fill_raw_index_store_before_pointer` (#6568); the hoisted predicate and
the staged row pointers are on the repair list (1798256487-cb86, 1798256487-8ad7).
