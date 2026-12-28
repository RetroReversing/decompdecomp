---
title: a byte offset zeroed after the loop's hoisted global address is loop.c's own; write the subscript (agbcc)
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
families: cursor_counter_offsets, counter_companion
---

A counted loop over a table of 0x1C-byte records whose draft steps a byte offset beside the counter (`off = 0; do { ..
q = base + off; .. off += 0x1C; i += 1; ep += 1; } while (i < G->count);`). Every instruction is right and two rows in
the loop's preheader are the other way round: the target has `mov ip, r2` (the global's address, hoisted out of the
loop) and then `movs r7, #0` (the offset's zero); ours has the zero first.

The offset isn't in the source. An offset the C zeroes itself comes before what loop.c hoists; one that loop.c makes by
strength reduction gets its zero after the hoisted values. So write the product, and drop the offset's start and step:
`q = base + i * 0x1C;`, or `off = i * 0x1C;` at the top of the body. Both forms: 60 -> 0 (`fast_judge.py`; the first
confirmed by `compile_and_diff`). The second is also exact under old_agbcc and agbcc `-fprologue-bugfix`, so the match
doesn't tell the three apart.

What failed on the same 60 (two dozen tries by earlier sessions): the offset as `u32` (60) or `u16` (520), `off = i`
(60), `off = 0` before the guard (60) or before the counter (205), and every local for the global's address (1015 to
1295, 2590 before the guard: it takes a high register, `push`/`mov r8`).

The library already writes this: `cursor_counter_offsets` gives the first form, and `prove_chain.py --families all` from the
saved best reaches 0 in one step (`counter_companion`). Nobody had run it, so run it before trying spellings by hand.
One function; the same behaviour is known from KMC GCC 2.7.2
(docs/learnings/function/kmc-search-loop-byte-offset-is-loops-giv.md).
