---
title: a self-store kept through a pointer, a load through an argument that puts later stores in source order, and a word table named before its test (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

Three N64 functions, all `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`, scores from the app's judge.

**A row of global stores in source order (39 instructions, 1285 -> 0).** m2c drafts `G = G;`, which cse deletes (1895).
Through a pointer, `u16 *p = &G; *p |= 0;` (or `*p = *p;`), it stays, as `addiu; lhu; sh` on one register (1285), the
same score as a volatile cast, so no `volatile` is needed. The other half is where `arg0->word` is read. Read right
after the first store and before the rest, the later global stores depend on the load, get equal scheduler priorities and
keep their source order, with `li -1` beside its store. Read where m2c puts it, they are reordered. One store later: 120,
two later: 240. The load matters only through a word pointer or m2c's cast: read as a member of a record type (`mem/s`)
it does not conflict with scalar globals (515 at best). A hill climb over statement order alone, with the member read,
stopped at 350. Rule: `global_self_store_through_pointer`, then `statement_slide_far` and `statement_slide`.

**A record's word table named before the test (28 instructions, 1275 -> 0).** The target makes `p + 4` in the delay slot
of the count test. `s32 *tbl = h->offsets;` before the `if` gives it; `h->offsets[i]` inside the arm folds the 4 into the
load (760). The count is a `u16` local. Written with records, the table entry's address also needs its own pointer
(`r = &T[i]; h = r->h;`): `T[i].h` adds the base second (115). Rule: `word_table_base_local_before_if`, after
`narrow_masked_local`.

**A 12-byte record copy in a `u16` loop (63 instructions, 1270 -> 0).** Exact on the first compile as
`for (i = 0; i < 8; i++)` over a typed record array with `a[i] = b[i]`. The library reaches it from the draft too:
`word_block_copy`, `loop_argument_inline`, `asm_address_read_width`, `m2c_refinement`, `statement_into_next_block`.
