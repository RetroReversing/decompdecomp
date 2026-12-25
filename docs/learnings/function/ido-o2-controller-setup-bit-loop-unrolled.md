---
title: IDO -O2, six flag tests in a row, two against globals and four against one record pointer, are one unrolled loop over a record table
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 111-instruction N64 controller set-up: a nested loop clears a table of 0x1C-byte records, a call returns the mask of connected pads,
then each record's flags are set or cleared by its bit. The saved best was 3535 and m2c's own draft scores 11025.

Symptoms: `andi $t7, $v0, 1` and `andi $t0, $v0, 2` against plain globals, then four `addiu 1; sllv; and; beqz` tests that share one
record pointer (`0x18($a1)`, `0x34`, `0x50`, `0x6C`). The clear loop has two cursors set to the table and ends in `sltu` against the
symbol that follows the table.

What matched (isolated judge, then the app recorded 0; ido-5.3 gives 0 for the same C):

1. Both parts as `for (i = 0; i < 6; i++)` over a typed `ChannelRecord table[6]`, the second testing `mask & (1 << i)`, and the callee
   declared to return `s32`: 270 on the first compile. IDO makes the two cursors, the end symbol, the two folded tests and the four
   shifted ones itself.
2. The inner loop on one line, `for (j = 0; j < 3; j++) { table[i].axis[j] = 0.0f; }`: 270 -> 0. With the store on a line of its own
   the pointer steps before it (`addiu $v1, 4; bne; swc1 0($v1)` for `swc1 4($v1); bne; addiu`). A `while` or `do` with the step on
   its own line after the store is exact too; `j != 3` in place of `j < 3` changes nothing (270).

From m2c's draft the same function is a chain of library steps (decomp-repair #5811): `m2c_unrolled_bit_flag_records_for` 11025 -> 1713,
`m2c_record_cursors_goto_column_nested_for` 470, `m2c_byte_result_bit_tests_word_local` 0.

Measured on the otherwise finished draft, with byte arithmetic in place of the record type:

- The column's address as `&G + (i * 0x1C) + (j * 4)`: 700, one cursor for both loops. As one sum, `&G + ((i * 0x1C) + (j * 4))`, or
  as a subscript of a record or row type: 0.
- The outer loop left on `&G + (i * 0x1C) < &END`: 1720.
- From 470, the callee's prototype alone as `s32` leaves 210 and its result's local alone as `s32` 395; both together 0.

The scores are controlled (one edit at a time under the judge), on this one function.
