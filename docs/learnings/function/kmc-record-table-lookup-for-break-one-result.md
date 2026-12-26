---
title: A record table lookup with an unused 8-byte frame is a for loop with the element from its counter and one result local (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
families: m2c_goto_table_search_return_member_for, stepped_record_loops, typed_record_loops
---

What the function (or case) looked like and the exact compiler and flags:

Two N64 leaves of 20 and 21 instructions that go through a global table of 0x5C-byte records by a global count: one
returns a member of the first record in use, the other clears every record's flag and returns the last one's member.
Both have `addiu $sp, $sp, -8` with nothing stored in the frame, the count read once and copied (`addu $a2, $v0, $zero`)
and a stepped element pointer (`addiu $v1, $v1, 0x5C` in the slot of the loop's `bnez`).

The source change, and the measured result before and after (scores, the judge used):

`for (i = 0; i < COUNT; i++) { p = &TABLE[i]; .. }`, `s32 ret = 0;` first and one `return ret;` at the end. 0 at the first
compile for both (app judge), where searches from m2c's stepped-pointer drafts had stopped at 545 and 320.
The search sets `ret` and leaves by `break`. Its draft goes 1890 -> 0 with `m2c_goto_table_search_return_member_for`; the
other's 1145 -> 495 -> 0 with `stepped_record_loops` and `typed_record_loops`.

Failed experiments that would otherwise be repeated:

- `return p->value;` inside the search loop: 425. The result loses its register (`lw $v0, 0x10($v1); j; nop` for the
  target's `lw $a1, 0x10($v1); j; addu $v0, $a1, $zero`).
- A declared 8-byte local to get the frame. The frame comes with the indexed loop.

What is controlled evidence and what is one function:

Two functions of one game. The frame coming from the element's address being computed from the counter is an observation:
neither has an unused local, and m2c's stepped pointer has no frame.
