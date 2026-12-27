---
title: IDO schedules a for-loop initializer after global base loads
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-27
---

A 72-instruction N64 vehicle scan walks eight pointer slots. The target
excludes the current vehicle, skips null slots, narrows a segment difference
to a signed halfword, and adds the track period if the difference is
negative. It narrows again before testing the range. When the geometric
helper runs, the caller stores its result byte and returns the vehicle only
if that byte is nonzero. The profile was
`ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.

Recovering the single exclusion comparison, pointed-to track layout and
byte result reduced the inherited score from 1805 to 60. The typed
`do/while` version had all the target operations and registers. Its index
clear ran before both global address additions. The existing
`early_step_do_while_for` repair moved the initialization and step into the
bounded `for` header. IDO then cleared the index after both address
additions, and the app verified score 0.

The separated range guard scored 180, explicit global address carriers
scored 1417 or higher, and `-g3` scored 575 on the typed baseline. This is
another verified case of the existing
[counted loop rewrite](../finding/counted-do-while-early-step-as-for.md).
