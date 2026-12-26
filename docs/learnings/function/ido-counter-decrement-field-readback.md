---
title: IDO uses a temporary register for a decremented field when the branch reads the field directly
kind: function
compiler: ido-7.1 -O2 -mips1
evidence: controlled
date: 2026-12-26
families: [stored_temp_reread]
---

A 35-instruction N64 state update selected a record, decremented its signed counter, and changed a callback when the counter became nonpositive. The target loads the current counter into `$t1`, computes the new value in `$t2`, and puts the store in the `bgtz` delay slot. The address of the global state pointer stays in `$v0` for the later accesses.

The inherited IDO 7.1 MIPS II profile and saved source scored 420. The same source under `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712` scored 65. It named the decremented value as a local, stored it into the counter field, then compared the local. A previous trial reported no improvement from reversing the local declarations.

Keep the decrement and assignment in the field, and compare that same field in the next statement. IDO reused the assigned value for the branch without emitting a second counter load. The record update and register use matched at score 0. This was one controlled source edit under MIPS I and the app applied the exact source and profile together. The existing `stored_temp_reread` family generated the candidate directly from the score-65 source.
