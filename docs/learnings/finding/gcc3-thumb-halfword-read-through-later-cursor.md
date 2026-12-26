---
title: A hardware halfword read whose base is a low scratch register: read it through the later cursor
kind: finding
compiler: GCC 3.0 Thumb -Os
evidence: verified
date: 2026-12-26
---

A palette fade, same compiler and flags. The target reads `movs r1, #0xa0; lsls r1, #19; ldrh r3, [r1, #2]`.

`old = ((vu16 *)0x05000000)[1];` folds to a pool address; a block-local base pointer gives the two shifts but puts the
base in `r3`, the register the value is read into, and copies the incoming pointer argument afterwards (275). Setting
the function's later destination cursor to the block first, `dst = (u16 *)0x05000000; old = ((vu16 *)dst)[1];`, is exact
(0). Twenty spellings of the read and of the base pointer (struct view, array view, inline accessor, fences) did not move
it. Repair: decomp-repair rule `thumb_halfword_read_through_later_cursor`.

One function. Why the allocator prefers `r1` for a base that is also the cursor was not traced.
