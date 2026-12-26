---
title: Three loads then three stores, again and again: 12-byte record assignments
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 231-instruction N64 object spawner that fills a new object from a spawn record. The target has `lw $v0; lw $v1; lw $a0; sw; sw; sw`
eight times. The saved best, m2c's draft with search temporaries, stood at 3420.

With typed records and whole assignments (`obj->rot = spawn->rot;`), midpoints as `obj->pos.x = obj->mid.x = a + (b - a) / 2;` and one
`&&` chain for the loads that may fail, the first compile was 0 (app's judge). Reduced to edits of the saved best, only the eight
assignments matter: all eight 0, any one missing 10 to 870, one alone 3430 to 2075. The third loaded word stays in `$a2`, which m2c
passed to the next call as a third argument: that argument goes with the copy (20 with it).

What did not matter: the search's `if (0) goto` label, its empty fences, the order of the zero stores, the midpoints' temporaries.

decomp-repair rule `cast_word_triples_plain_or_staged_record_copies` makes all eight in one child, 3420 -> 0. Three of the eight alone
(the ones no temporary splits) reach 1210. One function.
