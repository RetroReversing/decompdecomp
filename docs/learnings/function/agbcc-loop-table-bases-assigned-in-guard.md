---
title: agbcc loop table bases assigned inside the guard, row offset from its index
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-24
---

A 62-instruction scan of a list of object indices (Army Men Advance, `sub_0801F0CC`). The target tests the
count, branches, and only then loads the table base into `r5`, with `adds r6, r5, #0; adds r6, #0x18` for a
second base; the field passed to the call is `r2 + r6`, the same row offset again.

The source change, from the saved best (`u8 *arr = ...; u8 *arr18 = arr + 0x18;` at the top, `q = arr18 + (e - arr)`),
each measured with the exact judge:

- assign both bases inside `if (i != n) {`, before the `do`: 1530 -> 1190;
- index into a `u8` local, `q = arr18 + idx * 0x28`: alone 1530 (no gain);
- both: 525. Then the existing families `reload_temp_inline` (20), `integer_pointer_sum` (10) and
  `constant_address_table_symbol` (0): the index list at a literal address had to be `extern u8 D_03005300[];`.

decomp-repair rule `thumb_loop_bases_into_guard` (PR 5548) makes the first two edits.

Failed: a `for (i = 0; i != n; i++)` loop with the table as a constant address inside the body compiled to a `b`
to the bottom test with no guard and no hoisted base (1615-1965).

One function; the rule's guards were checked on negative cases (a base read after the `if`, in its `else`, in its
condition or before it).
