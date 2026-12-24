---
title: reserving r7/r9/r10/r11 per function made no other open GBA function exact (sweep of 214 saved sources)
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

One GBA game, project profile `old_agbcc -mthumb-interwork -O2`. 214 open functions with a saved source were each
judged with the default flags and again with `-ffixed-rN` for every one of r7, r9, r10 and r11 that the target's
prologue never saves (and with `-ffixed-r7` alone).

The source change, and the measured result before and after (scores, the judge used):

No saved source scored lower with a register reserved (app's judge run locally, `judge-worker`). Then the four
handle-resolving functions that save r8 and not r7 were rebuilt from typed sources with several C spellings of the
resolve. The only large gain was a sprite spawner with three position parameters: 1085 with `-ffixed-r7 -ffixed-r9
-ffixed-r10` and `u32` parameters narrowed with `x = (u16)x`, against 2080 for the same source under default flags
and a saved best of 1725. It is not exact, so no profile was changed.

Failed experiments that would otherwise be repeated:

About 3000 parameter types, K&R definitions, narrowing spellings, resolve spellings and return types of that spawner
under the three reserved registers: floor 1085 (the handle takes r5 where the target has r8). The other three: C
resolves under every reserved set scored worse than their saved bests.

What is controlled evidence and what is one function:

The sweep covers one game and only the sources saved at the time: a different source shape may still need a reserved
register. See also `agbcc-r8-without-r7-is-one-basic-block.md`.
