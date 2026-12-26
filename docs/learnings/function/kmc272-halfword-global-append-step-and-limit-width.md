---
title: A list append on a halfword global counter steps with ++, not += 1, and the loop limit is u16 (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 51-instruction leaf that sorts the indices of a table into two `s16` lists, each with its own `u16` global count. The
target loads the count into `$v0`, forms `addiu $v1, $v0, 1` before `sll $v0, $v0, 1`, stores the index and then the count,
and copies the limit (`move $a1, $v0`) after the entry test.

| source, from the saved best | score |
| --- | --- |
| `list[G] = i; G += 1;`, `s32` limit local | 545 |
| the limit local `u16` | 430 |
| `G++;` in both arms | 115 |
| both | 0 |

- `list[G++] = i;` in a plain `for` is 630: the count's store then moves above the list's.
- A plain `for (i = 0; i < LIMIT; i++)` with `list[G] = i; G++;` is exact too.
- The library reaches 0 from the saved best without a new rule: `indexed_store_counter_step_staged` (115), then
  `global_copy_tested_reread` (0).
