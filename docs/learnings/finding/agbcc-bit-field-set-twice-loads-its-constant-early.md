---
title: A bit-field constant loaded before another field's store and used after it is the field set twice
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-25
---

A GBA menu screen (agbcc -mthumb-interwork -O2) fills one sprite (OAM) entry through bit-fields: position, shape,
size, 256-colour flag, tile number, priority, affine mode, matrix number. In the target the flag's mask is loaded
before the tile number is stored (`movs r7, #0x20; mov r8, r7`) and only used after it (`mov r0, r8; orrs r3, r0`).

With `bpp = 1` once, before the tile number, the load and the `orrs` stay together before the store. Written before
and again after it,

    spr.bpp = 1;
    spr.tileNum = 0x200;
    spr.bpp = 1;

every row there agrees: combine merges the two identical ORs at the place of the second, and the constant keeps the
place of the first. Where the constant's register is shared with later entries, both ORs are printed instead: `orrs`
with the same register before and after the tile number's store. That is the plainer sign of the same source, probably
one set-up macro.

Two screens of one game (3,680 and 3,624 bytes) have it; the first was exact with it, the second agreed at every such
row in a draft with six halfwords left elsewhere. Checked by linking at the real address and comparing bytes.
