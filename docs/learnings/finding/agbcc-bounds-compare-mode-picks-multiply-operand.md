---
title: The mode of a map bounds test decides which register agbcc multiplies by the width
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-25
---

A GBA tile lookup (agbcc -mthumb-interwork -O2) shifts two u16 pixel coordinates down by 3, returns 0 when either is
outside a map record's u16 `width` and `height`, then reads `map[tx + ty * width]`. The target keeps a copy of each
coordinate (`lsrs r2, r0, #0x13; adds r6, r2, #0`) and multiplies with `adds r2, r7, #0; muls r2, r0; adds r0, r2, #0`.

What made it exact, from 1375 on the last step:

    u32 xs, ys;  u16 tx, ty;
    xs = arg0 >> 3;  tx = xs;  ys = arg1 >> 3;  ty = ys;
    if ((u16)(arg0 >> 3) >= M.width || ys >= M.height) return 0;
    idx = tx + ty * M.width;

- The two copies need both types: a u32 that is compared, and a u16 made from it that is used in the index.
- The first compare must be in halfwords. Compared as u32 (`xs >= M.width`) the width is loaded zero-extended to a
  word, cse gives the product that word register, and the row is `muls r0, r7` (1175). Compared as u16 the width is
  loaded as a halfword and the product keeps the extended halfword, which gives the target's copy, multiply, copy.
- `tx >= M.width` is a halfword compare too, but it loses one of the copies (1375). The repeated `(u16)(arg0 >> 3)`
  keeps both.

The modes were read in the RTL dumps (`-da`). Checked on a second lookup of the
same shape: its draft with the u32 compare was 1155, and changing only that compare to `(u16)(arg0 >> 3)` made it 0.
