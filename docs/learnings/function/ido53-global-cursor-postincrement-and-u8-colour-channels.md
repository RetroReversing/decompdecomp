---
title: IDO 5.3 -O2, a primitive and fill colour setter from float channels - `u8` locals and `G++` packets (16825 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
families: [global_packet_split_stores_postincrement, m2c_scaled_colour_channels_u8, global_packet_typed_postincrement]
---

## Case

A 185-instruction N64 leaf: four `f32` parameters times 255 become bytes, written as a primitive colour word and as a 5-5-5-1 fill colour
through a global display-list cursor. Recorded under ido-7.1 with a searched best of 2772. The 5.3 sign: each channel is masked into a
temporary and moved back (`andi $t9, $a0, 0xFF; ..; or $a0, $t9, $zero`). The conversions are IDO's float-to-unsigned sequence
(`cfc1; ctc1; cvt.w.s; .. andi 0x78; .. lui 0x4F00`), which m2c drafts as `(s32)`.

## Source change and scores (exact judge, isolated, all under ido-5.3; the app recorded 0)

    u8 r, g, b, a;
    r = (u32) (arg0 * 255.0f);  /* and g, b, a */
    { Pkt *p = (*(Pkt **) &G)++; p->w0 = 0xFA000000; p->w1 = ((r & 0xFF) << 24) | ((g & 0xFF) << 16) | ((b & 0xFF) << 8) | (a & 0xFF); }
    { Pkt *p = (*(Pkt **) &G)++; p->w0 = 0xF7000000; p->w1 = (PACK5551(r, g, b, a) << 16) | PACK5551(r, g, b, a); }

| what differs from that | score |
|---|---|
| nothing | 0 |
| the cursor stepped as `G = (u8 *) p + 8;` | 1935 |
| the fill colour in a word local set above its packet | 15 |
| the same local as `u16` | 115 |
| the same local set between the packet's two stores | 0 |
| `r << 24` without the mask (m2c drops it as redundant) | 590 |
| the four conversions between the first packet's stores | 330 |

From m2c's untouched draft: `global_packet_split_stores_postincrement` 15870, `m2c_scaled_colour_channels_u8` 0 (decomp-repair #5695).

## The packet rule on other drafts

A value m2c computes between a packet's two stores goes above the packet when it reads only parameters and locals, and stays between the
stores when it reads a global: a fog setter whose scale comes from a global is 1860 with it inside and 3225 above. Two constant words
that m2c shows second word first are the macro's order, reordered by the scheduler: of eight setters judged both ways, six are nearer
with the first word first (559 against 784, 1875 against 2235) and two further (1070 against 845, 5578 against 5423).

## Failed experiments

- `u32`, `s32` or a mask in the `_SHIFTL` macro, and the channels' declaration order: identical code.
- Channels as `s32` (the alpha `u32`) set with `(u8)` casts: 2410 with the old cursor step. `u8` for three and `u32` for the alpha: 7490.

## Scope

The table is controlled (one change at a time) on one function. The placement rule was seen on two functions, so it is a lead, not a law.
