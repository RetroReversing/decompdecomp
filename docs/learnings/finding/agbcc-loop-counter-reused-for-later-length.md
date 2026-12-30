---
title: agbcc: a later value held in the loop counter's register was stored in the counter
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-30
---

What the function (or case) looked like and the exact compiler and flags: a loop over seven records with its counter
in `r3`, then `bl strlen; adds r3, r0, #0; movs r0, #3; subs r0, r0, r3; lsls r5, r0, #3`.

The source change, and the measured result before and after (scores, the judge used): `i = strlen(text); x = (3 - i)
* 8;` with the finished loop's `i`: 10 -> 0 (the app's judge).

Failed experiments that would otherwise be repeated: a length local or the expression written directly has no copy
(375); reusing `x` puts the copy in `r5` (10).

What is controlled evidence and what is one function: each spelling was judged alone, on one function.
