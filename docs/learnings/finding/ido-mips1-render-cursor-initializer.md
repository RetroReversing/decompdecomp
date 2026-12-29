---
title: IDO places cursor address arithmetic differently outside a for initializer
kind: finding
compiler: IDO 7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: observation
date: 2026-12-29
---

A Quake N64 rendering helper visits sixteen effect records and
dispatches entries whose float field passes a double threshold.
The saved draft scored 910 under MIPS II and 60 under MIPS I.
A prior isolated trial recovered the typed record cursor and
counted for loop, scoring 20 under MIPS I.

The last difference was the order of two `addiu %lo` instructions
completing the cursor base and threshold addresses. Moving only
the cursor assignment from the comma-separated for initializer
to the preceding C statement produced score 0. The counter's
zero assignment stayed in the for initializer. The app rejudged
and saved the exact C and profile.

With the original typed C, IDO 5.3 and adding `-g3` to IDO 7.1
each scored 20. Exchanging the initializer assignments inside
the for also scored 20.

The [`ido_cursor_initializer_before_for` rule](https://github.com/RetroReversing/decomp-repair/pull/8161)
produced exactly the verified source from the 20-point candidate.
An unbraced conditional that directly controls a for loop is
outside the rule's shape. The result measures this one function.
