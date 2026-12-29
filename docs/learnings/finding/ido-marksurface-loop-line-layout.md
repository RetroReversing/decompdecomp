---
title: IDO MIPS I mark-surface loading matches with a one-line guarded loop
kind: finding
compiler: IDO 7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-29
---

A Quake N64 BSP model loader builds a list of surface pointers. The
published desktop function has the corresponding loading role.
[Official Quake source](https://github.com/id-Software/Quake/blob/master/WinQuake/model.c)

The saved draft scored 295 with MIPS II and 75 with MIPS I. Under
MIPS I, declaring the external word as an unsized array and
accessing element zero scored 60. Moving only the pre-loop
store and the guard to one line also scored 60. Putting the store,
guard, and entire loop on one physical line scored 0.

The existing `ido_same_line_block_collapse` and `unsized_extern_array`
repairs produced the exact candidate together in the isolated
judge. The app independently rejudged and saved it with the
per-function MIPS I profile.

The one-line loop is compiler-sensitive scaffolding. Preserve
its line layout when editing nearby source. The result establishes
instruction equality for this one function and compiler profile.
