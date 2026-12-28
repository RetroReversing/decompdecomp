---
title: records taken from a counted pool are a member post-increment each, though the target stores the count once
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-28
---

A GBA quadtree node split of 269 instructions that takes four 0x2C-byte records in a row from a counted pool. agbcc
`-mthumb-interwork -O2`, matched in the app.

Symptom: every row right except the first record's product. The target multiplies in a second register and copies the
result back (`adds r2, r1, #0; muls r2, r5; adds r1, r2, #0`); ours multiplies in place (`muls r1, r5, r1`). The target
reads the count with one `ldrh`, steps it in registers (`adds r0, r1, #1`, then `lsls`/`lsrs #0x10` before each later
`muls`) and stores it with one `strh`, so drafts hold it in a local with one more local per step.

Fix, 245 -> 0: each record is `d = &o->pool[o->count++];`, the `u16` member itself post-incremented four times, with no
local for the count. agbcc drops the stores between, which is why the target shows only one.

Failed: over 40 variants with the count in a local (types, a copy of it, the product in its own local, operand order)
never gave the copy. The closest natural spelling, a `u16` local post-incremented (`n = o->count; d = &pool[n++]; ...;
o->count = n;`), is much worse: it changes registers through the whole function.

The rule `thumb_pool_records_taken_by_member_postinc` (decomp-repair #7869) makes the edit in one child for two to four
records: 245 -> 0 from the saved best, 500 -> 0 from the spelling with the product inline.
