---
title: A word stored at a scaled index plus an offset: look for the pointer's own load (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 335-instruction N64 animation command player (a `switch` over packed commands). The saved best scored 765 and the
library stopped at 750.

One arm was another program: `*(s32 *)(obj + idx * 4 + 0x8C) = v;`, an array inside the object. The target loads a pointer
from 0x8C and indexes that (`lw $v0, 0x8c($v0); .. addu $v1, $v1, $v0; .. sw $a0, 0($v1)`).

- the store through the pointer member, value written in place: registers and order still differ;
- the same with the value in a block-local first, `{ s32 val = (hi << 16) + lo; (*(s32 **)(obj + 0x8C))[idx] = val; }`: 0.

A 95% similar matched function had the typed C, and copying its cases was exact as well. In both, one call passes three
arguments to a function whose matched C takes four: the target sets no `$a3`, so the call was made without a prototype.
`signatures.py` reports it as a missing argument; adding one scores 160.

decomp-repair rule `scaled_index_field_store_through_pointer_member` (765 -> 0).
