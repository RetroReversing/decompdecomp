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

A 111-instruction N64 state update repeated the same predecessor pattern
on the same compiler profile. The saved draft scored **340**. Using the
verified one-argument first helper and one word index with an explicit
signed-halfword conversion at the second call scored **14**. Correcting
two independent entry helper calls, whose callee bodies confirmed the
actual argument counts, brought that to **4**. Writing the nested byte OR
as a compound assignment at its original field address brought it to
**0**. With both surplus entry arguments present, the compound assignment
variant scored **10**.

Making the index local a halfword scored **745**. Narrowing at the
assignment into the word local scored **68**. The app verified the
exact version with typed callback pointers and the following helper's
verified word result declaration. This adds an independent caller with
separately measured companion edits.

A 127-instruction N64 player-state function gave the same result on the
same profile. Two predicates take no arguments, as confirmed by tracing
their incoming registers. Correcting those calls moved the score from
**351** to **51**. The single word index, sole signed-halfword argument
and late cast moved it to **4**. Updating the nested byte directly with
a compound OR scored **0**. The app verified the result with a typed
callback pointer, pointer-returning allocator and the two index helpers'
actual result types.

The direct nested byte update alone tied at **351**. The signed-index
shape alone scored **304**. Combining it with the nested byte update
without the predicate corrections gave **300**. These controls separate
the predicate correction from the repeated stack and field effects.

An 88-instruction caller matched on the same profile. The no-argument
predicate declarations scored **336** from **636**. The single-word index
and late signed-halfword cast alone scored **300**. Together they scored
**0** while preserving the original address-plus-offset construction for
a callback.

The callback actually enters a return-only stub at the end of a
neighboring function's current extent. The target stores that entry's
address even though it is unreachable by fallthrough from the preceding
body. Adding the offset to a function-typed base made IDO emit a separate
`addiu` and scored **540**. Naming the verified callback entry directly
restored **0** with the typed callback pointers and allocator declaration.
App verification checked the linked bytes with this direct reference.

A 68-instruction state transition matched **1267 → 0** on the same
profile. Its draft guessed four arguments for the first helper and
three for the second. The confirmed one-argument first helper and
two-argument second helper, together with a nested byte update rooted
in the shared state slot, scored **177** when the outer pointer still
used an integer carrier. Using the typed pointer and direct global
assignment scored **0**. Both typed-state forms with the one-word
index and late signed-halfword cast matched byte for byte.

Two word locals scored **4** with the same typed pointer changes.
Narrowing the single local at its initialization scored **70**. This
caller independently reproduces the interaction between the signed
index's source lifetime and the stack spill, even with additional
apparent argument registers live before the calls.
