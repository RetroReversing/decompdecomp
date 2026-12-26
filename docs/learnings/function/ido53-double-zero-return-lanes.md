---
title: IDO 5.3 clears both return lanes for a double zero
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-26
---

A 34-instruction N64 numeric update returns zero after conditionally storing
a double result. The draft returned `0.0f` and scored 350 under the app's profile.
The target clears `$f1` with `mtc1 $zero, $f1` before the final floating branch,
then clears `$f0` on the shared path to `jr $ra`. The draft emitted a `nop`
where the target cleared the odd lane.

Changing the declaration from `f32` to `f64` and returning `0.0` scored 0.
Removing a stale, unused second argument from a helper call also kept the exact
bytes with the corrected return type. The helper argument change alone scored 350.

The linked judge still rendered different relocation labels for the `lui` of a
split-double constant. The labels resolve to the same high half. The app
confirmed all linked bytes matched. This is one verified function; the
`ido_double_zero_return_lanes` rule checks that both clears reach the shared
return before offering the type change.
