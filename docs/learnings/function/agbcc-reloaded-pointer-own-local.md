---
title: agbcc: a pointer loaded again from a global was a second local (ROM tables indexed as literal arrays)
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

A 76-instruction Thumb step function: a state record behind a pointer in IWRAM, two signed halfword ROM tables indexed
by a frame number, then limits on the result. The m2c draft was 2430.

What gave the match, with the app's judge:

- `if (kind == 0) { if (x > A) f = 6; } else if (x > B) f = 6;`, each arm with its own compare and store; agbcc
  cross-jumps them into the target's one `cmp`. A ternary or a `limit` local does not give it.
- The pointer read again for the last test is a local of its own (`Obj *q = G;`), not `p = G;`: 430 -> 405 with the
  literal tables, 25 -> 0 with the tables as symbols. `local_web_split` makes no child when the first load is the
  declaration's initializer; decomp-repair rule `reloaded_pointer_in_inner_block` (PR 5546) writes it as
  `{ Obj *p = G; ... }`.
- The tables written `((s16 *)0x08......)[i]` then take `thumb_rom_word_table_literal_array` (405 -> 0): the table's
  address is loaded before the index.

Failed: `*(s16 *)(ADDR + i * 2)`, `(*(s16 (*)[])ADDR)[i]` and struct views of the tables all compile alike (index
first). Controlled evidence: one function; the rule's refusals were checked on homemade snippets.

The m2c draft itself (2430) needs no hand edit: `goto_paths_written_out`, `fixed_address_indexed_array`,
`branch_value_loop_test` (1000), then rule `thumb_ternary_bound_and_literal_pointer_symbol` (decomp-repair PR 5553:
the ternary bound as two arms plus the literal address as `D_...`, each worse alone) reaches 0.
