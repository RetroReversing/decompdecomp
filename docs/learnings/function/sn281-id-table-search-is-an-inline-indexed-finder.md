---
title: sn281 id table search is an inline indexed finder
kind: function
compiler: SN GCC 2.8.1 -O2
evidence: observation
date: 2026-12-29
---

South Park: Chef's Luv Shack func_80206150 (61 instructions), SN GCC 2.8.1 `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp32` (`-mfp64` also exact). A search of `{s16 id; s32 value}` entries ending at `id <= 0`.

A `goto` loop with a cursor copy scored 60 (the cursor copy scheduled before the key's sign extension). A
`static __inline__` finder taking `(Entry *p, s16 id)` with `for (i = 0; p[i].id > 0; i++)` returning the value or -1
scored 0 at the first compile (rule `goto_id_table_search_inline_finder`, decomp-repair #8177).

Failed: the same finder stepping the pointer (`p++`) or with a second cursor (1905, 2855).

One function: not a controlled experiment.
