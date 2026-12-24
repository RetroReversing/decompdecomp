---
title: A local byte array compared as words reads through a pointer local, not a cast (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1
evidence: verified
date: 2026-12-24
---

A 67-instruction N64 record lookup: an 8-byte name copied into `char name[8]`, then compared as two words with each
record in a counted loop. Compiler `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`.

The target sets `addiu $a1, $sp, 0x10` at the loop's entry and loads `lw $v1, ($a1)` and `lw $v1, 4($a1)`. With
`((s32 *) name)[0]` in the condition the words load from the frame (`lw $v1, 0x10($sp)`) and the invariants keep other
registers: score 615. With `s32 *key = (s32 *) name;` set before the loop and `key[0]`, `key[1]`: 0.

Failed: splitting `for (i = 0, rec = records; ...)` into statements before the loop without the pointer stays 615.
With the pointer, both forms of the `for` header are exact.

Library family: `local_byte_array_word_reads_pointer_local` (decomp-repair rule). One function; the rule's judged child
on the source before the fix is the controlled check.
