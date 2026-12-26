---
title: IDO 5.3 shrinks a frame when both double threshold locals are inlined
kind: function
compiler: IDO 5.3
evidence: observation
date: 2026-12-26
---

A 93-instruction N64 state update takes an unsigned halfword from a
record, passes it to one helper, and later passes its signed low half to
two more helpers. The target stores the zero-extended word at stack
offset 0x20, reads the signed halfword at 0x22, and saves that signed
value at 0x24 across the first of the later calls.

The draft's signed-halfword name had no initializer. Assigning the
original field value to a `u16` source local, passing that local to the
first helper, and casting it to `s16` at both later calls reproduced
all three stack accesses. The standalone judge scored 2. The remaining
differences were the frame adjustments, 0x48 in the candidate and 0x38
in the target.

An independent threshold read a double field into one local and
conditionally negated it into another before comparing it with 10.0.
Writing the same conditional expression directly in the comparison,
with the stable field read in the condition and both arms, removed
both double declarations. IDO shared the repeated read. The frame
became 0x38 and the app verified an exact match.

The active profile was unchanged throughout
(`ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`).
Saved score **393 → 0**. The initialized spill variant scored **2** in
the isolated judge. Keeping the loaded double in a named local while
inlining the conditional result still scored 2, as did changing the
declaration scope or applying `register`. Also removing the
unsigned-halfword load staging from the exact form scored 201.
These controls isolate the frame effect on one function.
