---
title: KMC -g three-way state ladder in a switch case needs if/goto dispatch
kind: finding
compiler: KMC GCC 2.7.2
evidence: observation
date: 2026-12-24
---

A 297-instruction N64 vehicle state handler, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2 -g` (the `-g` added: the
epilogue's `jr ra` slot is empty). A six-case `switch` whose every case tests one state field: `beq 1` to the far arm,
then 0, then 2, with 0's arm first, 1's next and 2's last (a `beql` into a stub at the switch's end).

The source change that matched: in each case `if (v == 1) goto run; if (v == 0) goto start; if (v == 2) goto stop;
break; start: ..; break; run: ..; break; stop: ..; break;`. App judge: nested `if`s 1090-1280, all six rewritten 0.

Failed: a `switch` on the field adds `slti` (2050); rewriting one case only is worse or partial (710-3560); a single
`goto` from case 1 into case 6's last test with a `state` local stopped at 520.

Repair: decomp-repair rule `case_ladder_goto_dispatch` (all sites in one child). Evidence is one function; checked by
running the rule on three pre-fix candidates, each child 0.
