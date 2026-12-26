---
title: KMC GCC 2.7.2, a length called only for a nonzero vector: the zero is an else arm, and the length has its own local
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 54-instruction recursive walk over a node tree that keeps the largest `base + length + radius`. The saved best (20) had
only register rows: the target's last test, `beqz $v1`, has `addu $a1, $zero, $zero` in its slot where ours copied a
register just tested (`move $a1, $a0`), and the sum took `$a0` where the target sums into the load's own `$v1`.

m2c had written the test as a `goto` ladder with `y = 0;` before the last test, all in reused scratch locals. The source is

    if (v[0] != 0 || v[1] != 0 || v[2] != 0) { len = length(v); } else { len = 0; }
    dist = base + len;
    total = dist + node->shape->radius;
    if (*max < total) { *max = total; }

Written that way on typed records it was 0 at the first compile (isolated judge, then the app).

From the saved best five things go together: the tests read the array's words, the zero is an `else` arm, `len` and `total`
are locals of their own, and the stray second argument of the call goes. Subsets, isolated judge: `total` alone 200, the
`else` arm alone 730, array words alone 20, everything but `total` 15, everything but `len` 200, everything but the array
words 550, everything but the dropped argument 200, all 0. Setting `len = 0;` before the test instead of the `else` arm: 175.

decomp-repair rule `vector_nonzero_call_else_zero_own_locals` offers the five as one child (20 -> 0). One function so far;
which pass turns the ladder's zero into the register copy was not traced.
