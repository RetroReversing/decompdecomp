---
title: A resource lookup: elements instead of byte sums, and the returned row in a local (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

An N64 function of 45 instructions, gcc-2.7.2-kmc `-G0 -mips3 -mgp32 -mfp32 -O2`: it stamps a 12-byte record reached through a
global pointer, loads its data when the record's first word is zero, and returns a halfword read through that word. In the
target the store of a call's result sits in the next `jal`'s delay slot, and the sums are `addu $v1, $s1, $v1` (scaled index
first) except the last, `addu $v0, $v0, $s1`.

The source change, and the measured result before and after (scores, the judge used):

The saved best (325) used byte sums on a `u8 *` global with the scaled index in a temporary. fast_judge, then the app:

| edit | score |
|---|---|
| the temporary dropped, still byte sums | 185 |
| records, `D[arg0].m0` at every use | 5 |
| records, and `{ Rec *r = &D[arg0]; return ((u16 *) r->m0)[1]; }` | 0 |

The records came straight from a matched look-alike (`neighbours.py` listed it as 96% similar). decomp-repair rule
`global_pointer_word_rows_scaled_temp` (325 -> 5) and one more site in `returned_member_element_row_local` (5 -> 0), #6469.

Failed experiments that would otherwise be repeated:

- The return at 5 as `(D + i)->m0`, with a local for the global, a local for the member, or byte sums: identical instructions.
- The callee's prototype (`s32 *` result, `u32` and `s16` parameters): no effect on any step.
- Before the rules the library stopped at 130 from the 325.

What is controlled evidence and what is one function:

One function, each step measured on it. The same row local before a returned read is the shape of its matched look-alike
and of the rule's first case (a returned address).
