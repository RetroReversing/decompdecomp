---
title: Twenty symbols indexed by one byte offset are a per-frame task record, and an early table load places its statement
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 176-instruction N64 function that ends a display list, fills the frame's scheduler task and sends it. The saved best
(4526) kept m2c's shape: 21 externs stored through one shared `frame * 0x70`, and a held display-list cursor.

Written once from the target instead (the app's judge):
- one record array indexed by the frame global, `tasks[frame].type = 1;`, no local for the row or for `frame * 4`; the two
  end packets as `{ Gfx *_g = cursor++; .. }` blocks;
- three usage counters, `(x - table[frame]) >> k`, set right after the packets though their stores stand far below: the
  table loads come before the first store through an indexed address, and the scheduler cannot lift a load over that
  store. Where the load stands places the statement; where the store to a fixed symbol stands does not;
- together 2425 at the first compile. The one opcode difference left was a halfword stored in a table whose element
  address goes into the record later: `sh $v0, %lo(T)($at)` in the target, `sh $v0, 0($t2)` in ours, as cse shares the
  address. The table as an array of one-member records, `T[i].t = 2; .. = &T[i];`, gives 0.

Same score for `T + i` and integer sums of the address (2425): only the element type matters. The halfword stored
after the record's other members was 3775, before the counters 3395.

Controlled: decomp-repair `indexed_store_element_record` makes the last step (2425 -> 0) since #6449; before it, the rule
also rewrote arrays that were already records, and its child did not compile.
