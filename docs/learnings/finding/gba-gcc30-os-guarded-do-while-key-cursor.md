---
title: GCC 3.0 -Os, Thumb: a loop whose cursor init sits after the entry test is a guarded do-while
kind: finding
compiler: gcc-3.0-gba -Os -mthumb -mthumb-interwork
evidence: observation
date: 2026-12-26
---

A 64-instruction GBA buffer decryption loop with a 6-byte key cursor (`gcc-3.0-gba -Os -mthumb -mthumb-interwork
-mcpu=arm7tdmi`; 325 at -O2). The target tests `p != end` first and only then computes `key + 6` and sets the cursor.

`for (k = key; p != end; p++)` sets the cursor before the test. `if (p != end) { k = key; keyEnd = key + 6; do ... while
(++p != end); }`, with the state update `s = (x | (s << 8)) - C` split into `mix = x; s <<= 8; s |= mix; s -= C;`, went
555 -> 0 in one step (decomp-repair rule `thumb_ring_key_cursor_guarded_do`). The guard form alone gives 430.
`keyEnd` set before the cursor instead of after it leaves 60.

Also from the same session, same profile: m2c's `s16` stores of a constant with bit 15 set to an I/O register spelled
as a dereference need `u16` (600 -> 0, rule `thumb_io_store_high_bit_halfword_unsigned`); two `continue` guards are
what keeps a `cmp #0x90` that a `switch` with an empty case loses (byte-identical against 365).

One function each.
