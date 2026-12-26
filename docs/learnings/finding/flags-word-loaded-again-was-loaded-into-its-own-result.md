---
title: a field loaded twice in one block was first loaded into the variable that is then masked
kind: finding
compiler: SN GCC 2.7.2 (sn-n64-272-0006) -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A sprite list drawer, 350 instructions. Within one block the target loads `r->flags` for `(flags << 17) & 0x3000000` and loads it
again for `(flags & 0x60) << 23`, with no store or label between. cse joins two such reads however they are cast.

The first load went into the result's own variable: `attr = r->flags; attr = (attr << 17) & 0x3000000;`. The second statement
overwrites the only register that held the field, so cse has nothing to reuse. The target shows it: the loaded word and the
result share a register (`lhu $a1; sll $v1, $a1, 17; and $a1, $v1, $v0`).

The absolute values beside it are `abs()`: one instruction pattern with its own branch, so no block ends there, and the first
product's `mflo` sinks below the second absolute value.

The source change, and the measured result before and after (scores, the judge used):

Both arms, with `s = (s * abs(v)) >> 12;` in one statement: 745 -> 485; then the tested flags kept in a halfword local, 160. Rules:
`scaled_products_and_masked_flags_whole_statements`, `tested_field_shifted_after_stores_kept` (decomp-repair #6231).

Failed experiments that would otherwise be repeated:

With `abs()` for both and the flags read in place: 3900. Casting either read (`s16`, `u16` of the masked value) changes nothing; masking
before the shift gives 1655. A volatile read reloads the field too, but it is not the source.

What is controlled evidence and what is one function:

One function, the same shape in two arms.
