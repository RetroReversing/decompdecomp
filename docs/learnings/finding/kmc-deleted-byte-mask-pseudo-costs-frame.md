---
title: KMC GCC: a byte mask that combine folds away still costs 8 bytes of frame, so the frame is too large with no slot used
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What it looked like: an N64 overlay function (366 instructions, Top Gear Rally 2) that reads two RGBA5551 pixels from a
palette and widens the channels into a colour kept in a saved register. Every instruction was the target's apart from
stack offsets, order and registers, but the frame was 0x18 too large (`addiu $sp, $sp, -0xB8` for `-0xA0`) and no
instruction used the extra bytes.

The source change: `r = (p >> 8) & 0xF8; g = (p >> 3) & 0xF8;` became `r = (p >> 11) << 3; g = ((p >> 6) & 0x1F) << 3;`,
at both pixels. fast_judge went from 987 to 265 and the frame became the target's. The channel instructions
(`sra`, `andi 0xF8`, `srl`, `andi 0xF800`) are the same either way.

The mechanism, read in the `-da` dumps: storing the masked value in a `u8` member makes `(set (reg 206) (and ..))`
followed by a zero extension of its low byte. combine folds the pair but leaves `(use (reg 206))` with a REG_DEAD note.
The .lreg dump lists such a pseudo as `ST_REGS or none`, global gives it no register, and reload gives it an 8-byte
stack home. Three of them here were the 0x18 bytes. In the shifted form combine leaves no such pseudo.

How to find it: save the passes (`passes.py --save`), then list the pseudos of the .lreg dump that the .greg dump's
"Register dispositions" lack. Each is a stack home; look its number up in the .rtl dump to see which expression made it.

Tried before that without effect on the frame: the colour as a union, a bit-field struct or a word; the angle in an
`s32` or `u16` local. Removing statements one at a time pointed at the channel lines, which is a quick way in.

One function's exact match (the final C is 0 in the app). The library rule is `rgba5551_channels_five_bits_shifted`.
