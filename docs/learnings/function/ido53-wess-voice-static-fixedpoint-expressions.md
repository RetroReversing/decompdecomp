---
title: IDO 5.3 WESS voice setup: SDK ABI and static fixed-point expressions
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A 209-instruction WESS voice-setup routine matched with the exact profile above.
Its public counterpart is `TriggerN64Voice` in
[pinned DOOM64-RE n64cmd.c](https://github.com/Erick194/DOOM64-RE/blob/205d765a8e1fa129899cc8be9558358f3a8c6c76/doom64/n64cmd.c#L251).
Local and independent exact judges agreed. The ordinary app save recorded matched
status and best score 0; saved source hashes, header, compiler profile and all 209
instruction rows were independently verified.

Recover the actual ABI before tuning arithmetic. The installed authentic SDK header
defines a 28-byte `ALVoice`, a 6-byte `ALVoiceConfig`, and `ALGlobals` with its
synthesizer as the first member. Allocation takes synthesizer, voice and configuration
pointers and returns a signed word. Start takes eight arguments: synthesizer, voice,
wavetable, float pitch, signed halfword volume, unsigned byte pan, unsigned byte
effect mix and signed word time. The fourth argument therefore follows the mixed
integer/float ABI. The setup routine itself takes one WESS voice pointer; an inherited
argument register in a caller does not imply a no-argument function.

Native WESS records are distinct from SDK voices: the voice status is 20 bytes,
track status 80, patch map 20 and patch information 24, including a 20-byte wave
record. Signed byte loads establish signed patch-map pan, fine adjustment and
pitch-step fields; other accessed amplitude and key fields are unsigned. The narrow
pan assignment and upper-then-lower clamp reproduce the native sign extension.
Pitch adjustment uses the positive branch first and a double-precision literal.

The public routine's seven block-local statics have real roles: track pointer,
adjusted volume, pan and pitch, SDK configuration, pitch ratio and attack time.
Keeping their original scope recovered forwarding that equivalent file-scope
declarations did not. Using the adjusted-volume static as the product and attack
accumulator, with unsigned fixed-point shifts, further recovered the native temporary
register sequence. These earlier changes were combined reconstruction work, not
isolated evidence for each layout or scope choice. No synthetic frame padding,
unused arguments or register qualifiers were added. An unused double declaration
was retained from the published counterpart; no causal effect is established for it.

The final controlled comparison improved **476 to 0**: in each sound-class arm,
assign the unsigned product shifted by 13 directly to the adjusted-volume static,
instead of first assigning the product and then assigning its shifted value.
The arithmetic and storage role remain the same for supported amplitude ranges.
Both arms changed together; neither arm was tested in isolation. Persistent register
choices and final call scheduling changed, but a compiler-internals mechanism was
not established. This is one verified compiler/source pair, not a general rule about
folding assignments or changing signedness. IDO 7.1 and adding `-g3` were worse on
the measured intermediate source; neither result is an isolated compiler comparison
of the final solution.
