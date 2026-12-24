---
title: KMC -g: read a member array element and its head through one element pointer
kind: function
compiler: KMC GCC 2.7.2 -O2 -g
evidence: verified
date: 2026-12-24
---

A 207-instruction N64 sprite drawer (KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2 -g`), whose saved best was an m2c
draft (8410 under its own `-O2`, 7544 with `-g`).

A typed rewrite (records for the sprite, its frames and texture, early returns, an `else if` chain whose arms each call
the drawer) plus an unused `char buf[0x80]` for the 0x80-byte hole in the frame judged 55 with `-g`: only
`$v0`/`$v1`/`$a0` rows at the two reads of the frame array. `e = &p->frames[i]; tex = e->tex;` and later
`e = p->frames; tex = e->tex;` through one element pointer: 55 -> 0 (app judge).

Tried without effect (55): `(p->frames + i)->tex`, `p->frames[0].tex`, a ternary or an `if` for the index clamp.
`p->frames + i` through the pointer at the first site only: 10. A full `prove_chain` on the 55 candidate did not
improve it. Now decomp-repair rule `member_element_reads_through_one_pointer`.

One function; the register choice was not traced in the allocator.
