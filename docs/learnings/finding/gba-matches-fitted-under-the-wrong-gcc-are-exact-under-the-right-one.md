---
title: C matched under GCC 2.96 with fences or -freorder-blocks can still be a GCC 3.0 program; count and then re-match the holdouts
kind: finding
compiler: gcc-3.0-gba -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi (camelot-gcc GCC 2.96, agbcc for comparison)
evidence: verified
date: 2026-12-26
---

A GBA program's project compiler was camelot-gcc and most of its matches were under it. To ask which compiler built it,
every matched function of 12 or more instructions (75) was judged alone, saved C unchanged:

| profile | exact |
|---|---|
| gcc-3.0-gba `-O2` | 69 |
| camelot-gcc `-O2 -freorder-blocks` | 67 |
| camelot-gcc `-O2` | 52 |
| agbcc, old_agbcc | 6 |

58 are exact under both camelot-gcc and gcc-3.0-gba and say nothing. Four were exact only under camelot-gcc
`-freorder-blocks`, which looks like evidence for it. It is not: that C had been fitted to 2.96, and all four are exact
under gcc-3.0-gba. Two close with `discarded_result_void` or two chain steps (`branch_orientation`,
`sum_into_dying_operand`), one with `discarded_result_void`, and one with a plain `switch` in place of an `if`/`goto`
draft with a `__repair_literal` temporary (220 -> 0).

Among open functions, nine saved bests were exact under gcc-3.0-gba with no C change and none under camelot-gcc or
agbcc. The ARM functions are exact under none of them and say nothing. No address range followed either compiler.

So when two GCC versions both explain most of a program, do not stop at the counts: take each function exact under only
one of them and try to reach it under the other (`prove_chain.py --families all --toolchain ...` from the matched C,
then plain C). Only holdouts that survive that are evidence.
