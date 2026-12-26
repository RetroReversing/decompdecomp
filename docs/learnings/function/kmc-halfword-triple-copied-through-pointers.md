---
title: lwl/lwr, lh, swl/swr, sh between two pointers is one assignment of a three-halfword record (KMC GCC 2.7.2, 410 -> 0)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 26-instruction N64 leaf that copies two vectors of three `s16` out of a table's row: `lwl; lwr; lh; swl; swr; sh`, twice,
both loads before the first store.

A record with alignment 2 assigned whole gives exactly that: `typedef struct { s16 x, y, z; } V; *arg1 = row->a; *arg2 =
row->b;`, 0 at the first compile, and 0 from the saved best with only the copies changed.

Failed before: a packed one-word struct for the first four bytes and `*(s16 *)` for the tail. The word halves are right, but
the tail is `lhu` and comes after the word's store (410); a packed struct with the `s16` inside 3655.

decomp-repair rule `halfword_triple_word_and_half_copy_record` (#6465) writes it from the packed-word form and from m2c's own
`M2C_UNALIGNED32` form; both children are 0. One function.
