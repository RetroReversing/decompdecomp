---
title: IDO schedules a shared callback store in a conditional delay slot
kind: finding
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-27
---

A 64-instruction N64 state dispatcher assigns a global callback on the positive outcome of a predicate. A signed global halfword then selects between two distinct next-state callbacks. The target loads that flag before materializing the common callback and puts the common store in the delay slot of the flag branch. Both branches execute the store.

Assigning the common callback before testing the flag directly scored 0. Using typed fields or offset-based fields both matched, as did an early return or an `else if` for the outer predicate. An explicit local read of the flag before the common assignment preserved all operations and changed 27 registers, scoring 135. Duplicating the common callback assignment inside both arms scored 1055.

Trace the two separately linked next-state assignments before interpreting the common delay-slot store. The matched source has one common assignment and names the original distinct callback in each arm.
