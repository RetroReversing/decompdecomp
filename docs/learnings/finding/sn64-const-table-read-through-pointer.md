---
title: A row of a const table read through a pointer local loses the const: subscript the table at every read (SN GCC 2.8.1)
kind: finding
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: observation
date: 2026-12-26
---

An N64 object constructor of 450 instructions reads about fifteen members of one row of a table in ROM, between stores to
the object. The target loads members (`lw`, `lhu`, `lbu`) above earlier stores and keeps the row's address in one register.

With `extern const Row T[];` and `const Row *t = &T[i];`, reads through `t` stay below the stores: 7253. The same
source with `T[i].member` at every read: 4938. Only a read of the declared object is unchanging (RTX_UNCHANGING_P) for the
scheduler; a pointer to const is not. The row's address is still formed once, since cse keeps it, also past skipped `if`s.
A byte table read as a call's argument in the same function needed const as well: 120 -> 0.

Rules: `row_pointer_reads_const_table_subscripts` (table not const yet), `row_pointer_reads_already_const_table`,
`const_extern_read_table`. This is one function; an earlier rule's case (41 instructions) shows the same.

In the same function, the first two members of a record just allocated are set through the global that holds it, not through
the local: 785 -> 120 (rule `allocated_record_first_members_through_global`). The target shows `sw $v0, %lo(G)` and then a
copy of `$v0` that is stored in the frame and not read.
