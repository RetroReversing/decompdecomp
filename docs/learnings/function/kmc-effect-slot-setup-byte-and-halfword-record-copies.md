---
title: KMC GCC effect slot setup whose six-byte and three-byte copies are whole records
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

A 133-instruction N64 function that fills one slot of an effect ring, saved at 3035 with a packed `{ s32; s16; }` copy.
Written from the target with typed records it judged 1025 at the first compile and 0 at the second.

What the target shows, and the C it is:
- `lwl/lwr; lh; swl/swr; sh`: a record of three `s16` assigned whole. The packed word and halfword record ends in two byte
  copies instead (600 on the finished source).
- three `lb`, then three `sb`: a record of three bytes assigned whole. Member by member it is 1325.
- `addiu r, $zero, 0xff` stored three times: the bytes are unsigned. As `s8` members set to -1 it is 150.
- a stack halfword loaded with `lhu`, then `sll 16; sra 16; slti 0x100`: an `s16` parameter clamped in a conditional,
  `m = n > 0xFF ? 0xFF : n;`. As a `u16` parameter 1060; clamped in place with an `if` 735.

decomp-repair: `byte_triple_reads_record_copy` and the packed site of `halfword_triple_word_and_half_copy_record` take the
plain form of the saved best from 3375 to 1215, and library families from there to 0. One function, no controlled test.
