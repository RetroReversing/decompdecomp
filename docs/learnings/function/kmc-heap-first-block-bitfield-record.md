---
title: kmc heap first block bitfield record
kind: function
compiler: KMC GCC 2.7.2 -O2
evidence: observation
date: 2026-12-26
---

A 28-instruction heap start: it rounds a buffer's address up, stores it in a global, and fills the block's 0x10-byte header, whose
word at 8 holds a flag byte and a 24-bit size. KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`.

The target masks the size twice (`and` with -8, then with 0xFFFFFF built by `lui; ori`). Casts and masks fold into one
0xFFFFF8 constant whatever their spelling; a store to `u32 size : 24` after `u32 flag : 8` keeps both.

The source change, by the app's judge (770 -> 0): the header as a record with those bit-fields, the block's offset in a local set
before the global's store (`a = (s32) p - 0x80000000; G = p;`), and `G->extra = 0;` last. Alone or in pairs: bit-field 440,
offset 995, order 950, bit-field and offset 30, all three with the other words still stored through `*(s32 *)` casts 690.
With those stores as record members the load of `G` may pass them, and the order is exact.

A matched function that called the same code inline had the shape already: compile the matched neighbours' form first.

One function; decomp-repair rule `packed_block_header_init_bitfield_record` carries the whole edit in one child.
