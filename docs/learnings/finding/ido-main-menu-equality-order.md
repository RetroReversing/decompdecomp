---
title: IDO main-menu address comparisons need both operand orders reversed
kind: finding
compiler: IDO 7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-29
---

A Quake N64 main-menu draw routine compares its current menu word
to a table address twice. The saved draft scored 652 on MIPS II
and 532 on MIPS I. The existing `second_name_same_address` and
`unused_result_callee_void_one` repairs together reached 40.
They used a second linked name for one reference to the menu
table and corrected the draw call's return declaration.

The remaining eight register differences came from two identical
patterns. The target and candidate loaded the current menu word
and prepared the table address in the same instruction order,
but the temporaries were assigned to opposite operands. Both
IDO 7.1 and IDO 5.3 scored 40 under MIPS I.

Putting the cast symbol address first in both equality tests
reached 0 with IDO 7.1. The app rejudged and saved the match.
The single-comparison edits and removal of the address alias
were unmeasured. The alias is compiler-sensitive scaffolding.

The new [`global_address_equality_operand_swap` rule](https://github.com/RetroReversing/decomp-repair/pull/8154)
produced the exact saved C from the 40-point candidate.
It groups cast word-versus-address comparisons separately from
the existing memory equality rule's per-site edits.
