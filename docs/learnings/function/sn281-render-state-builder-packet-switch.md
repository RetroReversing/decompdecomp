---
title: a sprite render-state builder: a 16-case switch over whole combine packets, 17440 to 0 (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-29
---

A 645-instruction N64 function that compares each piece of wanted render state with a cached global and writes F3DEX2 packets
through a global cursor. The saved best (m2c's gotos and one record per temporary) scored 17440.

Written once from the target with typed records, the SDK's packet macros on `gfxDlCursor++`, `&group->parts[i]` for the `* 0x3C` address and
one `SYNC()` macro for the guarded pipe sync: 560 at the first compile. m2c's nested compare chain that meets at one shared packet write is
`switch (mode) { case 0x1100: gDPSetCombine(gfxDlCursor++, w0, w1); break; ... }` with a whole packet in every case: cross-jumping makes the shared
tail, and the order of the bodies in the target is the order of the cases in the source.

The last 560: a local of its own for the combine index where the geometry mode's had been reused (400 left), and the green channel
handed to the colour macro as `(c & 0xFF00) >> 8` instead of `c >> 8` (0): the target has `andi ...,0xff00; sll 8`, not `srl 8; andi 0xff; sll 16`.

Controlled: with only the green channel undone (400), decomp-repair's `channel_mask_before_shift` gives 0 (#8373). The rest is one function.
