---
title: IDO puts a narrowed halfword complement's mask in the call delay slot
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-27
---

Two render-state wrappers pass the complement of an unsigned halfword,
masked to its two low bits, to a draw helper. The targets load the halfword
into `a0`, complement it into a temporary, and apply the mask to form the
argument in the delay slot. In both functions the active profile was IDO
5.3 `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.

With the helper ABI and child publication restored, `draw(~index & 3)`
scored 305 in each function. IDO put the mask before the call and moved the
result into `a0` in the delay slot. `draw((u16)~index & 3)` scored 0 in both.
The narrowing preserves the low bits selected by the mask. The app recorded
byte equality on both functions (45 and 57 instructions).

A halfword or byte local holding the complement scored 55 in the shorter
wrapper and introduced frame differences. In the longer wrapper, a halfword
or byte local declared after the existing live pointer scored 10. It kept
the correct frame and delay-slot mask, but loaded the complement input into
`v0`. A word local there scored 15. An inline halfword narrowing under
IDO 7.1 `-O2 -mips1` had scored 10 on the longer wrapper.

The `halfword_complement_before_masked_call` rule matches the typed member
form with the same offset, mask, and call delay-slot flow. It generated a
byte-identical candidate from the shorter wrapper's typed 305-point
checkpoint. The longer wrapper was matched by manually transferring the
source expression to its raw halfword access.
