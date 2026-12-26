---
title: IDO 5.3 uses different argument registers for compound index updates
kind: finding
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-26
---

A 32-instruction N64 state transition calls the same index setter in two branches. MIPS I
load-delay nops in the target and nearby functions pointed to IDO 5.3 `-O2 -mips1`. The original
profile, IDO 7.1 `-O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`,
scored 220. The saved IDO 5.3 candidate scored 20.

In the first branch, `set(index + field * 3)` emitted `addu $a0, $t8, $v0`. Writing
`index += field * 3; set(index);` gave the target `addu $a0, $v0, $t8`.
In the second, `set(index * 3 + 2)` held the multiplication in `$a0`. Writing
`index *= 3; index += 2; set(index);` kept the intermediate in the target's `$t9`.
The two locals were dead after the respective calls.

The isolated judge scored the first edit 15 and the second 5. Both together scored 0.
The app reverified and saved the exact IDO 5.3 profile and source for this function.
The rule `call_argument_scale_compound_before` offers the two changes.

Changing signedness or adding `-g3` kept the alternate baseline at 20. An explicit unsigned
shift and subtraction in the second expression fixed the shift destination alone, at 15
with the first branch unchanged.

These are controlled comparisons on one function. The compiler pass responsible for
choosing the operand order and intermediate register was not isolated.
