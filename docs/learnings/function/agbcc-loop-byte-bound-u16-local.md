---
title: A loop's byte bound read through a u16 local gives the kept offset the lower register
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

A 48-instruction loop over a table of 16-byte records, bounded by a byte it reads again at each test, `i < g->n + 4`,
with an inner `do { } while (f(i, &g->e[i], ..) != 0)`. The target computes `i << 4` once, copies it for the inner loop
and only then sets the next index: `adds r4, r1, #0; adds r6, r5, #1`. The saved best had every instruction, those two
in the other order (20), and eleven or so spellings by three agents never moved them.

Two edits, only together: the index stepped at the loop's end (`i++`, or `i = i + 1`) instead of `j = i + 1; .. i = j;`,
and the bound read through a `u16` local in the test, `for (i = 0; i < (n = g->n) + 4; i++)`. The first alone is 40, the
second alone 20, both 0 (app judge). Library rule: `thumb_loop_byte_bound_through_u16_local` (decomp-repair #7799).

Why (from the pass dumps, `passes.py --save`):
- Both copies are gcse's: it keeps `i << 4` and `i + 1` for later blocks and writes them in that order at the end of the
  block. A next index the C sets itself comes before gcse's copy, whatever the statement order.
- With the plain `for` only the registers of the counter and the kept offset are exchanged: priorities 0.464 (13 refs, 84
  live) and 0.455 (5 refs, 22 live). The `u16` is widened by a shift pair at both copies of the loop's test, which
  combine drops after flow has counted live lengths, so the counter is 92 live (0.424), the offset is allocated first
  and takes r4. No instruction is left of it in the code.

No effect on the registers: a `u8` or a word local for the bound, `for (;;)` with a `break`, `continue`, the record's address or the global
in a local, the global as a literal address (about 700 combinations, `grid.py --batch`). `(Ent *) ((i << 4) + (s32) g->e)` in the
inner loop gives `adds r1, r4, r1`; `&g->e[i]` gives `adds r1, r1, r4` (5; family `index_first_address_sum`).
