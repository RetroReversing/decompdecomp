---
title: a row counter passed as (s16) is strength reduced to y<<16 (SN GCC 2.8.1)
kind: finding
compiler: SN64 GCC 2.8.1 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-24
---

A 569-instruction N64 stats screen draws rows of text at rising y. The target loads `lui $s0, 0x5F`, adds `0xA0000`
with `addu $s0, $s0, $s7` between rows (the constant loaded inside the loop, not before it), and passes `sra $v0, $s0,
16`; the first two rows pass plain `0x4B` and `0x55` from the same register. m2c writes the later ones as
`0x5F0000 >> 0x10`, `0x690000 >> 0x10` and so on.

The source was one `s32 line`: `line = 0x4B; ... line = 0x55; ... line += 10;`, every call given `(s16) line`. The
sign extension becomes a giv that loop.c strength reduces, with new additions loop.c does not hoist.

Measured (exact judge): an explicit `line = 0x5F0000; line >> 16; line += 0xA0000` scored 350 (loop.c hoisted the
constant); an `s16` variable 7370; `s32` with `(s16)` at every call 60. The last row was a scheduling one: an empty
`do { } while (0);` after `titles[0] = A; titles[1] = B;` keeps the store ahead of the next global's `lui` (60 -> 0,
rule `fence_after_address_table`).

The same function copied two record pointers from a stack temporary (`sw` at 0x150/0x154 then `lw $t2/$t3; sw` to
0x148): a two-pointer struct filled through an inline "pointer or NULL" helper and assigned whole.

One function; the constant-hoisting explanation is a hypothesis from the dumps, not traced in the compiler source.
