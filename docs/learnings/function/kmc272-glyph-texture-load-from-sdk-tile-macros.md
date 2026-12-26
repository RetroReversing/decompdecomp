---
title: A glyph's texture load in three size arms is the SDK's tile macros on the global cursor
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 422-instruction N64 function: one display-list load of a font glyph for 4-bit, 8-bit and 16-bit images, then a pipe
sync. The searched best stood at 24157 and was a wrong program (one arm wrote a word it never set). Written from the SDK
as `gDPLoadTextureTile_4b`, `gDPLoadTextureTile` twice and `gDPPipeSync`, each packet
`{ Gfx *_g = cursor++; _g->w0 = A; _g->w1 = B; }`, it was 3925 at the first compile and 0 at the second (the app's judge).

The second compile changed two things: the glyph's `s` and `t` are `u32` (the line length's shifts are `srl`, ours
`sra`), and the arms are `if`/`else if`/`else`, not a `switch` (the target tests `bnez`, then `bne` against 1).

The target's frame of 0x90 bytes, which nothing uses, needs no declaration: the search had added a 144-byte array for it.
The packets' cursor steps (`cursor + 0x18`, `+ 0x20`, ..) look out of order in the listing; they are plain `cursor++`.
