---
title: walked record pointer indexed inner loop
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 104-instruction N64 routine (SN GCC 2.8.1 -O2, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`): an outer
counted loop over 0x1C4-byte records, an inner loop over 15 save entries with a call, and a 0x50-byte record copy of
unknown alignment (`lwl/swl` loop and `lw/sw` loop). The target keeps the record's base in one saved register (stepped
0x1C4) and a second register set to base + 8 in the inner loop's preheader, reading the first key byte through the base
and the second through the other.

The source change, and the measured result before and after (scores, the judge used):

m2c draft 6938. A typed rewrite with `while (1)` loops, the copy as one record assignment and a record pointer walked
with `p++` scored 1051: the loop pass reduced the walked pointer to base + 9. With `p = &recs[i];` at the head of the
loop body and no `p++`, plus `key = p->key;` and a helper reading `p->key[0]` and `key[1]`, it was exact (0).

Failed experiments that would otherwise be repeated:

The outer loop as a `goto` loop with `p++` gets to 45, with only the counter's and the key pointer's saved registers
exchanged; one-shot loops around any single statement did not turn them (45 to 135). Writing the copy as two
hand-written loops (packed and word records) under `(src | dst) & 3` scores 410 in the finished source; the one record
assignment, or `__builtin_memcpy` with the constant `end - start`, scores 0. A `for` header `i++, p++` with the indexed
element was not exact (1510).

What is controlled evidence and what is one function:

One function. decomp-repair rules `walked_record_pointer_indexed` and `m2c_alignment_tested_end_local_copy_memcpy`
(#5396) write the two changes; the second takes the machine draft from 6938 to 1769 by itself.
