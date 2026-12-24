---
title: sn two column panel const table and argument locals
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 194-instruction N64 panel drawer: a loop of boxes and two name lines per row, then a loop of numbered headings
(app's judge, 0).

Source shapes that mattered:

- Both loops test at the top and jump back: the condition is a small inline `lt(i, K)` helper. A plain `for` is
  rotated (the same draft judged 1550).
- The row's `s16` x is read into a local, used for both boxes, then reused in place for the names' column:
  `x = x + (s16) (off + 4);`.
- The flag's two derived values are each in their own `do { } while (0)`.
- The names go through a local: `name = rec[k].name; draw(.., name);` (1870 -> 355 with the rule that does both calls).
- `fmt(buf, f, (mode != 4) + i)` with the comparison in a local first (355 -> 140).
- The column table is `extern const s16 T[];`. It is read through an address in a register, and only the
  declaration's const lets the load pass the store of a stack argument (140 -> 0). A const cast at the read changes
  nothing.

Tried without effect at 140: casts, record or 2D declarations of the index table, a pointer local for it,
`(s16)` casts on the sum. `s16` prototypes against `s32` ones for the text call made no difference either.

Rules: `call_member_element_argument_block_local`, `call_argument_comparison_term_local`, and a site of
`const_extern_read_table` for a table address built in a register.
