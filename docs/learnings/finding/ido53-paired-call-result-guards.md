---
title: IDO 5.3: retain two used call-result locals before guards
kind: finding
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-31
---

In Quake's Demon_Melee (`80004960`), a final typed candidate with the verified native call
interfaces scored 11. Staging two call results together in genuinely used scalar locals made the same
88-instruction target byte-identical under IDO 5.3:

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`

The change declared an `f32` length and an `s32` predicate result after the existing real vector locals.
Each received its original call exactly once and fed its original guard. This generic synthetic sketch
illustrates the change; it is not extracted game C:

```c
/* Before */
if (measure(vector) > limit) return;
if (!visible(subject, observer)) return;

/* After: declarations follow the existing vectors. */
float length;
int can_hit;
length = measure(vector);
if (length > limit) return;
can_hit = visible(subject, observer);
if (!can_hit) return;
```

The candidate's frame changed from 80 to 88 bytes. Its three vector bases moved from stack offsets
40/52/64 to 48/60/72, while the saved-register offsets stayed at 24/28. The eleven remaining differences
had all been stack operands; the combined source matched them without padding, extra vectors, widened
values or unused storage. This does not identify the original source variables' physical homes or a
compiler pass responsible for the change.

The baseline already used the actual globals record, a float-returning movement call, and a one-pointer,
float-returning length call. Earlier isolated length-local and predicate-local probes each scored 11,
but used older interfaces. Their results do **not** establish that both locals are individually necessary
under the final interfaces: no new final-interface single-local ablations were measured. This is one
verified joint source change, not a complete factorial experiment or a universal frame-sizing rule.

The local exact result was independently verified by app trial `fc521e8e0efa119f9ff3`, then saved with its
header and IDO 5.3 profile. The persisted source equalled the candidate apart from a trailing newline;
the database and summary recorded matched score 0. The trial-save path had no cached `last_diff`, so no
additional saved-diff compilation was claimed.

The merged JSON proposal is [decomp-repair #8694](https://github.com/RetroReversing/decomp-repair/pull/8694).
Its generated child was privately checked against the exact source; the rule is a judged proposal with
stated return-type assumptions, not proof of a callee's interface. Recover native contracts first, as in
[the float trace-mode finding](ido-native-float-trace-mode.md), and retain the
[real return types needed by native ports](../../../src/decompnet/app/guide/port.md).
No game-derived C, target bytes or raw compiler intermediates are published here.
