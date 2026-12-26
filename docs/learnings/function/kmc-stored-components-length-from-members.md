---
title: A length from components read back from the record they were stored to (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 62-instruction N64 function that picks a
collision box by index and stores half of two extents and their length, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`.
The saved best (807) kept both components in float locals, stored them, and squared the locals.

The source change, and the measured result before and after (scores, the judge used), all in the app's judge:

- `p->m10 = (A) / 2.0f; p->m18 = (B) / 2.0f; p->m14 = sqrtf(p->m10 * p->m10 + p->m18 * p->m18);`: 807 -> 10
  (decomp-repair rule `stored_component_pair_length_from_fields`, #6531);
- then the library's `pointer_slot_base_local`: 0.

Written once with the records of a matched neighbour that ends in the same three statements: 0 at the first compile.

Failed experiments that would otherwise be repeated: the same readback with the record pointer loaded first and the index
in a local (120); the greedy chain of families from the saved best stopped at 270 within its cap of 400 variants.

What is controlled evidence and what is one function: the scores are one function's.
