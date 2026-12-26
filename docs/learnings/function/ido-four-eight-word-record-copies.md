---
title: IDO 5.3 alternates copy registers in eight-word record assignments
kind: function
compiler: IDO 5.3
evidence: observation
date: 2026-12-26
---

A 110-instruction N64 leaf copies 0x80 bytes and then a separate signed
halfword at offset 0xA0. It selects the destination from a table of
0xA8-byte records. The target alternates `$at` with one temporary
register in each eight-word group. That temporary changes only at
offsets 0x20, 0x40, and 0x60.

The saved source expresses the run as 32 individual word copies.
Writing it as four assignments of an eight-word record type reproduced
the alternating registers and the target's copy scheduling. The final
halfword stayed a scalar assignment. Both the typed table subscript and
the original explicit byte-stride address matched.

The exact profile was `ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.
The app score went **310 → 0**. Two-word aggregate groups scored 150,
while one whole aggregate or two sixteen-word groups produced a
different copy shape and scored above 10,000.

The existing `m2c_eight_word_member_copy_record_assign` rule accepted
hexadecimal offsets only. The draft used decimal 0, 4, and 8 before
switching to hexadecimal, which shifted the first group it could
recognize. After accepting both literal spellings, the rule emitted one
candidate with all four aligned groups and reached zero in the isolated
judge. An all-hex control emitted identical source before and after the
rule change. A nonconsecutive offset produced no candidate.
