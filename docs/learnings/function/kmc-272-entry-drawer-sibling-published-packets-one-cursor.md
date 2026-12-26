---
title: Entry drawer's sibling: two published packets on one cursor local, the frame array's pointer set before the test
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 158-instruction N64 function writes a display-list call through its `Gfx **` parameter, walks 0x10-byte entries in a
loop, builds one box record on the stack for each, and writes a second display-list call. Its best was m2c's untuned
draft (5443). The matched function just before it has the same shape
(`kmc-272-entry-drawer-inlined-neighbour-frame-pointer-one-arm.md`), so it was written from that function's records.
Scores are the isolated judge's; the app recorded the last one.

- `D[i]` subscripts: 6306; a cursor stepped in the header, `for (i = 0; i < N; i++, e++)`: 1541;
- `b = &box;` before `if (e->flags & 8)`, `b` in that arm and `&box` in the other (`addiu $s1, $sp, 0x10` in the branch's
  slot): 270. Setting `b` at the top of the body instead gives the same code, and so does writing the box set-up as a
  `static inline`;
- the size read written between the two centre stores (`cx = ox; w = size->w - cx; cy = oy; h = size->h - cy;`): 0.

From m2c's draft the library reaches 0 as well: `m2c_loaded_packet_published_postinc` 4829, `typed_record_loops` 4406,
`addressed_frame_record` 3481, `counted_for_cursor_step_to_header` 1741, `flag_table_byte_read` 1541,
`frame_record_pointer_set_before_test` 270, `same_line_store_reverse` 0. The two it lacked (decomp-repair #6982):

- `t = *arg0; ..; *(t + 0) = W0; *(t + 4) = W1; *arg0 = t + 8;` is a packet macro on a local cursor. The target copies the
  cursor and steps the loaded register (`addu $v1, $a0, $zero; addiu $a0, $a0, 0x8; sw $v0, 0x0($v1)`); m2c's offsets
  fold that copy away. One cursor local for both packets: 1541; one each: 1596.
- the frame array passed by name (`f(e, sp10)`) needs the pointer that `&box` got.

What did not help: joining m2c's three frame pieces into one record (2126 -> 2126). Without the two rules the greedy chain
of every family stopped at 570, with a fence and a pointer block standing in for the packets' cursor.

One function; the packet form and the pointer form are each shown by undoing them alone.
