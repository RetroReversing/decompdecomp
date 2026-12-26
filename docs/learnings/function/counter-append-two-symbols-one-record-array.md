---
title: Two symbols stored at a hand-scaled counter are one record array, and the counter steps last (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -O2
evidence: verified
date: 2026-12-26
---

A 44-instruction N64 function that appends an object and its squared distance to a global list (`-G0 -mips3 -mgp32 -mfp32
-O2`). The target works out `counter * 12` and then steps the counter in the same register (`sll; addu; sll; addiu $v1,
$v1, 1; sw $v1`), before both stores. The saved best (250) stepped it into a second register, ahead of the index.

The two symbols lie 4 bytes apart and the list ends where its counter begins, so they are members of one record array:
`extern Rec T[]; .. T[n].obj = p; T[n].dist = d; n++;` is exact (250 -> 0 in the app's judge). The compiler can tell that
a store to a declared array does not change the counter, so it reads the counter once and moves the step above the stores.

Failed (isolated judge), each half alone: the counter stepped last with the stores still through casts of the scalar
symbols, 910; the same with `((Row *) &A)[n].w0`, 1175 to 1285; word arrays `A[n * 3]`, 1175; the record array indexed by
a copy taken before the step (`i = n++;`), 250; a pointer to the element, 1275.

Repair: decomp-repair rule `counter_scaled_pair_stores_as_record_append` (#6431), 250 -> 0 in one child. No family of the
library improved the 250 before it (400 of 432 children judged).
