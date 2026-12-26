---
title: a table search indexed from the global copies the count and loads the base after the test
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the case looked like: two neighbouring searches through a table of records, a loop with a counter and a cursor stepped by the record size (`addiu $v1, $v1, 0x20`), the result a pointer or NULL. In the one over globals the target tests the count with `sltu $v0, $a2, $v1`, copies it (`move $a3, $v1`) and only then loads the table's address; the draft had no copy and other registers.

The source change (isolated judge, then the app): m2c's goto loop with a stepped cursor to `r = NULL; if (id > 0 && count != 0) { for (i = 0; i < count; i++) { if (table[i].id == id) { r = &table[i]; break; } } } return r;`. Global table and count: 125 -> 0. Table and count as parameters, three ways to accept a record: 165 -> 0. The table read as `*(s32 *) ((s8 *) table + i * 0x20)` compiles the same.

The loop optimizer makes the cursor and moves the global count's load out of the loop; a cursor kept in the C gets neither.

Failed experiments that would otherwise be repeated: a `for` that steps a cursor beside the counter (260; 1290 in the parameter one), the count read into a local first (145 with a subscript, 260 with a cursor), a `while` with a cursor (560), an inline search helper (1265), returning from inside the loop through a `switch` (800). The result set to NULL inside the guard, as m2c drafts it, leaves it unset when the guard fails, and with the indexed loop adds a stack frame (375).

Two functions of one game; decomp-repair rule `m2c_goto_cursor_search_indexed_for` makes the change.
