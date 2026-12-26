---
title: A float copy compared with itself before a call is a sqrtf the C lost (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 72-instruction N64 function that copies two
`s16` triples into a table's record, stores half of two extents and their length, KMC GCC 2.7.2 `-G0 -mips3 -mgp32
-mfp32 -O2`. The target has `sqrt.s; c.eq.s; bc1t; jal`. The saved best (675) read `v = sum; if (v != v) { p->m18 = z; v =
f(sum, ptr); }`: a search had replaced `sqrtf` by the callee's address name, and the square root went with it.

The source change, and the measured result before and after (scores, the judge used), all in the app's judge:

- `p->m18 = z; v = sqrtf(sum);` alone: 675 -> 540 (decomp-repair rule `sqrtf_lost_nan_self_compare`, #6517);
- then the stored fields read back, `sqrtf(p->m10 * p->m10 + p->m18 * p->m18)`: 85 (`m2c_value_temporaries_readback`);
- then the second record pointer a local of its own: 0 (`local_web_split`).

Written once from the target with records (`typedef struct { V3 a; V3 b; } Box;`), one shared pointer gave 85 and two
pointers 0, both in the first batch.

Failed experiments that would otherwise be repeated: calling the callee by its address name without the prototype
`f32 sqrtf(f32)` (925: no inline root); the pointer split alone (815); indexing the table at each store (2655).

What is controlled evidence and what is one function: the scores are one function's. That `sqrtf` expands inline with the
self-compare is the compiler's builtin (docs/learnings/finding/sqrtf-nan-retry-is-the-builtin.md).
