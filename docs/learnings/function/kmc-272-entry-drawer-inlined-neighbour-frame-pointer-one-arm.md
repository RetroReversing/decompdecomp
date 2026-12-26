---
title: Entry drawer: a frame record, its matched neighbour inlined, and a pointer to the record used in one arm only
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

A 170-instruction N64 function walks 0x10-byte entries and builds one box record on the stack for each. The m2c draft
(best 4374) had the record as a dozen `spXX` locals. Written once from the target, with the entry and box as records and
the matched function just before it pasted in as `static inline` (its field offsets are the box's):

- `for (i = 0; i < N; i++, e++)` over a typed cursor, two word calls' boxes as `&box` everywhere: 1396;
  `D[i]` subscripts instead of the cursor: 6910; `for (i = 0, e = D; ..; e++, i++)` turns the tests into `beql`;
- the size read written between the two centre stores (`w = size->w - cx;` before `cy = oy;`): 1126;
- `addiu $s1, $sp, 0x10` in the slot of an `if`'s own branch, passed in `$s1` in that arm while the other arm computes
  `$sp + 0x10` again: `b = &box;` before the `if`, `b` in the first arm, `&box` in the other: 0.

Setting `b` inside the arm puts the copy in the next branch's slot, and so does an inline helper taking `&box`; a
pointer declared in the innermost block is hoisted out of the loop.

Library rule: `frame_record_pointer_set_before_test` (decomp-repair #6789).
