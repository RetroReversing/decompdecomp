---
title: A polled serial reader from m2c's draft, exact only under old_agbcc
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-25
---

An 80-instruction GBA routine reads eight bytes through a polled halfword register, flipping a clock bit in a shadow
halfword and its port between reads. Its copy 0x80000 further on is the same code and matched with the same C.

The profile is part of the match. The same C scores 265 under `agbcc -mthumb-interwork -O2`, with only the order of the
shadow's load and the constant's copy wrong (target `mov r0, sl; ldrh r1, [r5]; orrs r0, r1`, agbcc loads first), 4955
under `camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi`, and 0 under `old_agbcc`. Judge a draft that agbcc
brings down to a few order rows under `old_agbcc` before respelling it: ten spellings of the update moved nothing to 0
under agbcc.

The source: `while (!(*(vu16 *)REG & 0x100)) { }`, `*p++ = *(vu16 *)REG;`, `SHADOW |= 0x100; PORT = SHADOW;`, all in
`for (i = 0; i < 4; i++)`. From m2c's draft under old_agbcc (4730): volatile reads alone 4110, `while` polls alone
4430, the shadow update alone 4530, the stepped cursor alone 4275, these four together 1715, with the `for` 0. The
library's rule is `gba_serial_poll_bytes_for` (4730 -> 0 in one child).

Failed experiments under old_agbcc: a volatile shadow 1075, `PORT = SHADOW |= 0x100` on it 1110, a bit-field for the
clock bit 1975, a signed halfword shadow 200, a local for the new value 1990.
