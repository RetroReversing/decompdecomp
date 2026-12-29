---
title: viewport setup packets written as post-increment blocks
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2
evidence: observation
date: 2026-12-29
---

A 67-instruction N64 viewport setup (SN GCC 2.8.1 -G0 -mips3 -O2), saved at 260. Measured:

- each display-list packet must be `{ Gfx *_g = gdl++; _g->words.w0 = a; _g->words.w1 = b; }`: only the post-increment
  with struct member stores keeps `move $a1,$v0` and the in-place `addiu` stored before the words. `u32` array stores,
  or `gdl = _g + 1;` as its own statement, scored 125 to 320;
- width and height computed into new locals (`w2 = (right - left + 1) >> 1;`), not back into `right`'s local
  (`local_web_split`);
- the allocator takes one argument; a second one in the draft was false.

Rule `word_block_cursor_bump_as_record_postincrement` covers the `u32 *` block spelling. One function.
