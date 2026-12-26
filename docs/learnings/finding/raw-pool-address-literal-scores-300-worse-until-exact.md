---
title: A float literal scores 300 worse than its raw-address read until the function is exact
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-26
---

In an N64 game whose modules are linked without the KSEG0 bit, a float constant's load is `lui $at, 0x21; lwc1 $f20, 0x64f4($at)`,
and saved bests read `*((f32 *) 0x2164F4)`. SN GCC 2.8.1 `-G0 -mips3 -O2 -mfp64`. The true source has the literal; the judge charges its two rows
150 each while any other row differs, and nothing once the function is exact: the same C was 5 with the raw read, 305 with `4.0f`, and
0 with either after its last register row was fixed.

So don't drop a literal because it scores worse, and take the 300 off when comparing. It can be what is missing: a raw read held in
a local before a loop scored 145, the literal `8.0f` written in the loop's three calls 0, the raw read written there 2396 (303 instructions,
a trail update; in the best's goto loop the literal alone was 827 against 15, since loop.c hoists nothing out of a goto loop).

The value: ROM offset = the function's `rom_offset` + (address | 0x80000000) - the function's address, as for a jump table
([score-one-is-wrong-case-labels](score-one-is-wrong-case-labels.md)).

The same function's best (15) had `count++; first += 0x78; offset += 0x78; trail++` cursors in a goto loop, its last three rows `move`s of one
pointer in the wrong order. One `do { .. trail++; } while (trail < 5U);` that subscripts the record (`h->points[trail][i]`,
`h->counts[trail]`) gives those pointers in the target's order; any one cursor left costs 600 or more (795, 770, 760, then 145).

Two functions of one game; where the judge adds the 300 was not traced.
