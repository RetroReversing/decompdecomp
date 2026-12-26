---
title: Whether a global is a scalar or a record's member decides which loads and stores stay in order
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

GCC 2.7.2 takes a store through a record member with a varying address and a scalar global not to alias. So the target's
reloads and store order say how each global was declared. Three N64 camera functions of one file, each stuck since the
first drafts (scores are the app's judge):

- **A table pointer loaded again after every store to another record's fields** (142 instructions, 2048 -> 0): it is a
  record's member itself. As a scalar `extern s16 **G;` its loads are merged into one and the arithmetic moves up (5090);
  as `extern struct { s16 **p; } G;`, with the float globals stored in a run as `extern struct { f32 x, y, z; } P;`, it is
  exact. The global that is *not* loaded again across the same stores (the record pointer they go through) is a scalar.
- **The word at offset 0 of that record** must be a member store (`p->m0 = v`, not `*(s32 *)((s8 *)p + 0) = v`): the `+ 0`
  folds to a plain dereference, which does alias the scalar pointer, and the pointer is loaded again (775 against 695).
  decomp-repair rule `first_field_store_through_global_pointer_member` (#6702).
- **A result global stored twice in one function, with a table read between that must not pass the first store** (135
  instructions, 2190 -> 0): as a scalar the first store sinks to the second (445); as a member of a record declared
  at the global's own symbol, or of a plain `extern R G;` that starts below it, the order is right but the address is kept
  in a register (700); as a member through an array or a cast, `extern R G[]; G->m = v;`, with the record starting 8 bytes
  below, the address stays in the `lui`/`swc1 %lo` pair and it is exact.
- **Three neighbouring word globals stored around a flag word's read-modify-write** (128 instructions, 3255 -> 0): scalars
  260, one record 120, the record with its third word stored before its second 0. A nested arm that sign-extends the
  `s16` parameter once for its test and its mask is an `s32` block local (315 or more without it).

All three start with, or call beside, the guard of `masked-flag-guard-chain-inline-predicates.md`; its rule now reads two
more draft forms (the `goto` form, #6702; the plain `||` form, #6705), and with these rules the library reaches all three
matches from the old bests.

What failed: the scalar spellings above in every statement order tried.
