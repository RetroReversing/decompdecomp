---
title: old_agbcc adds a constant base into the destination register only when the pointer is built in two statements
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

A 244-instruction Thumb resource loader (BG tiles, tile map and palette into VRAM through a decompressor or a DMA
record at a constant address). The target ended an address computation with `lsls r7, r2, #3; adds r7, r7, r1`,
where `r1` already held the VRAM base from the line above.

- `p = (u16 *)(0x06000000 + ((x & 0x1F00) << 3));` gives `lsls r0, r2, #3; adds r7, r0, r1` (score 20 with the rest).
- `p = (u16 *)((x & 0x1F00) << 3); p = (u16 *)((u8 *)p + 0x06000000);` gives the target's two instructions (10).
- In the row copy loop `*dst++ = *src++;` increments the two pointers in the other order than the target;
  `*dst = *src; dst++; src++;` swaps them (10). Both together: 0, the judge accepted exact bytes.

Getting there from a typed rewrite of the machine draft (score 2165): `do { } while (0)` around the rebase loop
(`for (...) dst[i] = src[i] + base;`) gave 1435, and a second one around the setup block (handle resolve, the three
offset tests and both VRAM addresses) gave 20. The library's `call_weight_ladder` family also reaches 20 from 1435.

Failed: the library's families from the score-20 source (1124 children) found nothing.
This is one function; the split-statement rule has not been tested on a second one.
