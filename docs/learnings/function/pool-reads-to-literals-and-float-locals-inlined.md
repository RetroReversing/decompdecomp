---
title: Raw pool reads as literals need every float local inlined at its stores in the same step
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function looked like: a 98-instruction N64 set-up function that spawns two objects and fills two float vectors of
each, kept at 20. The best read its constants as `*(f32 *) 0x..` into five float locals and stored those.

The source change: the reads as the ROM's float literals and each local written out at its stores, so a repeated value is a
repeated literal (`li.s` goes to the pool each time, the assembler does not share them). 20 -> 0 (the app's judge).
The literals alone 2100 and the inlined reads alone 3029, so neither step looks like progress by itself.

Failed experiments: the library's `float_literal_local_inline` and `block_float_literal_inline` take one local of the
five (2100), and a chain search over all families from the literal version found nothing better in 400 candidates. A repair
request asks for all definitions in one child.

One function; each edit judged alone and together.
