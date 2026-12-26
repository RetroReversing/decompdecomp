---
title: A record's byte offset local round an inner sentinel loop is a subscript, and the inner loop a for (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 93-instruction set-up function that ends by clearing a flag field in a table of 20-byte records and in each record's
sub-list, both ended by a zero key, over `s16` counters. The target shares only `sll $a3, $t0, 16` between the outer body
and the inner loop and scales the index again inside it (`sra; sll; addu; sll`).

| source, from the saved best | score |
| --- | --- |
| `off = i * (s32)sizeof(T)` local, both loops guarded do-whiles | 545 |
| the local dropped, `G[i].member` everywhere | 655 |
| that, with the outer loop a `for` | 655 |
| that, with the inner loop a `for` | 0 |
| both loops `for` | 0 |

A matched neighbour with the same two loops had the plain `for` form; copying it was exact at the first compile. No child
of the saved best scored below 545, because the offset local's removal is worse alone. decomp-repair rule
`record_offset_local_inner_sentinel_do_for` makes both changes in one child.
