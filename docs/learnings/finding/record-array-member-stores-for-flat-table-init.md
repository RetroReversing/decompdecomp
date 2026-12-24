---
title: a long table initialiser written as record members, not flat scalars
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 793-instruction straight-line N64 menu
table initialiser. m2c prints about 290 stores to address-named scalars in scheduled order; they cover 13 records of
0x44 bytes.

The source change, and the measured result before and after (scores, the judge used): one record type and an array of
it, each store written as `T[i].member`, ordered by record and then member offset: draft 19967, exact (0, the app's
judge). Where m2c printed a read of a global the function had set to a small constant (`G = 4; ... H = G;`), the
literal: the target's `lhu` reloads are the compiler's own (a spilled constant reloaded from where it was first
stored).

Failed experiments that would otherwise be repeated: the same order and literals with flat scalar externs, 11805. The
records with the global still read where the store comes later in the source, 5985. A chain `T[i].id = T[id].index =
id` for the second index field, 9472 to 10312.

What is controlled evidence and what is one function: one function. That member stores schedule differently from
scalar stores here is measured; why (`MEM_IN_STRUCT_P` in the dependence checks) is inferred, not traced.
