---
title: A leaf with an unused 8-byte frame and an argument copy is a matched look-alike inlined at its tail
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

A 94-instruction sequence-player function reads a one or two byte index, takes the address of a 7-byte record and then runs
the same code as a matched 82-instruction function (84% similar). The target has `addiu $sp, $sp, -8` with no stack access
and `move $a3, $v0` in the slot of the first test, after a load from `$v0`.

Source change and judge scores (saved best 1305):

- the look-alike's statements written in the body with record subscripts: 335; a helper of my own with `e[1]`..`e[6]`: 315
- the look-alike's matched C unchanged as a `static inline` copy, called with the record's address, its result unused: 75
  with the index built as `n &= 0x7F; n = (n << 8) | *p;`, 275 with `n = ((n & 0x7F) << 8) | *p;`
- the same with the three in-place steps `n &= 0x7F; n <<= 8; n |= *p;`: 0

Failed: an index reader inlined through `u8 **` (1415) or an out parameter (547), a `u16` index (590, 275 with the
inlined copy).

Library: rule `masked_shift_or_in_place_steps` (decomp-repair #6597); calling a matched look-alike as an inline copy is
on the repair list (1798257464-b57d). Which part of the inlined copy leaves the frame was not traced.
