---
title: m2c reserves every display-list packet first: write one block per command
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A straight-line display-list builder of 89 instructions. The m2c draft takes every packet pointer first
(`temp = cursor++;` several times, some stores through `temp + 1`) and stores the words later, in the scheduled
order. Its searched best stayed at 1350 over 49 attempts. SN GCC 2.8.1 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp64`.

Source change, app judge: one block-scoped packet per command on a local copy of the global cursor,
`#define CMD(pkt, a, b) { Gfx *_g = (Gfx *)(pkt); _g->w0 = (a); _g->w1 = (b); }` with `CMD(gfx++, ...)`, the cursor
published once at the end, the rectangle's two words as inline expressions of record fields: 60 (one `move`
ahead of the record address). Then a record pointer local set before the rectangle's packet
(`v = &rect_record; CMD(gfx++, ... v->x ...)`): 0. The library's `symbol_address_local` makes that second step.

Failed: from the searched best, the display-list families (`global_command_run`, `gbi_macro_commands`,
`gbi_post_increment`, `gfx_packet_postinc_cursor`, `display_cursor_record`, `gbi_block_cursor`) offered no child.

One function; the block-per-command shape itself is the SDK's Gbi macros.
