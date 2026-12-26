---
title: A found-flag asset search is an indexed while loop, and its twin matches with the same C (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Two 103-instruction look-ups in a hashed table of 16-byte records, each loading the record's data on a miss (saved bests
1852 and 770, both search-tuned m2c drafts with a cursor, `goto`s and a hoisted loop test). Written once from the target:

- The loop is `while (!found && count != 0) { if (cmp(entries[idx].name, key) == 0) { found = 1; .. } else { idx++; count--; } }`.
  GCC tests only `count` at the entry and threads the test into the found arm's exits; m2c shows that as `v = 1 == 0;` and
  `goto block_16;`.
- Index, don't walk: `entry = &entries[first]; .. entry++` is 3757 (loop.c adds a second pointer at the last member and
  the bucket's address gets its own `addiu 8`), `entries[idx].member` with `buckets[hash].first` / `.count` 470.
- `found = 0;` belongs after the hash call (470 -> 0): above it, the flag's register is saved and cleared early.

The second function is the same C with the table at another member and another relocator: 0 on the first compile. Run a
100% look-alike's match on the twin before anything else.

From m2c's draft: decomp-repair `m2c_found_flag_search_goto_test_as_while_index` (5359 -> 175 on both), then
`goto_shared_tail` (0).
