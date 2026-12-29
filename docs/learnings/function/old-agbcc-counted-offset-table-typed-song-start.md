---
title: An offset table's count and entry read directly, in typed records
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A 220-instruction GBA song starter: an offset table inside a sound bank is tested for its count, then an entry gives the
song, whose header and tracks fill a player record. Saved at 2065 under agbcc; it is old_agbcc -mthumb-interwork -O2.

The source change, 2065 -> 0 (app judge, an exact old_agbcc compiler trial applied to this function only): a rewrite with
records for the bank, song, player and channels, `for` loops with one counter, and the global as `extern Sound *G;`. The
first compile scored 2570. Then two edits:

- no local for the bank or the table, and the song stored and kept in one statement,
  `G->player->song = song = (Song *) ((u8 *) G->bank + ...)`: 200 under agbcc, 70 under old_agbcc;
- the entry as `*(table->offset + index)`, not `table->offset[index]`: the index is scaled before the table's address is
  added (`lsls r1, r5, #2; adds r0, r2, r0; adds r1, r1, r0`): 130 under agbcc, 0 under old_agbcc.

Failed: storing the song from its own local after computing it (2965, old_agbcc 2855); a local for the bank in the second
lookup (1390, old_agbcc 2510). Under the old draft agbcc and old_agbcc both gave 2065, so that tie said nothing about the compiler.

Also seen: `*(u8 *) t |= 0xFF;` through a cast compiles to a plain store of 0xFF, while `p->b[i] |= 0xFF;` on a member array
keeps the load and the `orrs`. An observation; the pass that decides it was not looked up.

decomp-repair rule `thumb_counted_offset_table_lookups_direct` makes the two lookups direct (2065 -> 1535). One function.
