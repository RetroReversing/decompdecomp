---
title: IDO 5.3 stages a signed halfword for a later call without a second source local
kind: function
compiler: IDO 5.3
evidence: observation
date: 2026-12-26
---

A 71-instruction N64 state callback selector matched with
`ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.
The target loads a halfword unsigned, subtracts one, and sign-extends the
result. It sign-extends the first call's argument a second time and stores
the initially sign-extended value in a word spill across that call.
The callee body consumes incoming `$a0`; it defines `$a1` before reading
it. The draft gave it two copies of the predecessor because both argument
registers were populated at the call.

Keep the subtraction in a single `s32` local. Declare the first callee
with one `s16` formal and pass that local. At the following call, whose
formal is a word, pass an explicit `(s16)` cast of the same local.
IDO moves the narrowing earlier and produces the signed word spill.

The app judge recorded **45 → 4 → 0** with the same flags throughout.
The score-4 form declared a second word local and assigned the narrowed
value before the first call. It had the right non-stack instructions but
used a 0x30 frame and a spill at 0x24. The call-site cast generated the
target 0x28 frame and spill at 0x20. A bounded repair chain reached 40
from the draft by changing how it staged the input load.

Changing the order or scope of the two word declarations, qualifying
either with `register`, or assigning the second local inside the call
left the score at 4. Reassigning the cast result to the sole local
immediately before calling the first callee scored 181. Moving that
reassignment between the calls scored 25. These are controlled variants
on one function. Inspect the callee before inferring its arity from a
populated argument register.

A later 63-instruction caller matched **286 → 0** on the same IDO 5.3
profile. Its draft passed the narrowed predecessor twice and passed a
global slot address as a third argument. The first callee consumed
incoming `$a0` and defined `$a1` before its only nested call. The
nested callee was a leaf that defined `$a2` from a global before
reading it. The two additional registers in the caller came from
staging the later operand and accessing the global pointer slot.
Passing the sole predecessor argument and moving the explicit narrowing
to the later call again matched. An explicit local alias for the global
slot changed only the frame and spill offsets and scored 4.
