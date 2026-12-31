---
title: IDO 5.3 WESS module size: native records and aligned marker view
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-31
---

A 179-instruction module-size routine matched with the exact profile above. Its
published counterpart is `wess_size_module` in
[pinned DOOM64-RE wessapi.c](https://github.com/Erick194/DOOM64-RE/blob/205d765a8e1fa129899cc8be9558358f3a8c6c76/doom64/wessapi.c#L208).
The standalone judge and an independent repeat returned score 0. The ordinary app
save then recorded matched status and best score 0; both saved-source hashes and
the function's compiler profile were checked, and a fresh app diff agreed.

Native access roles matter before register tuning. The routine initializes a
36-byte master record through its current master pointer, reads a 32-byte module
header and a 24-byte patch-group header, then sizes sequence, track, voice and
callback tables with strides 24, 80, 20 and 8. The published voice-record fields
total 20 bytes despite a stale comment saying 24. Initializing named backing-record
members directly scored 2575; using the observed master-pointer member accesses
restored native reloads and reduced the score to 15. This is evidence for this
source/profile pair's alias behavior, not a universal optimizer rule.

The file ABI was checked against native callees: open takes the original input and
returns a stream handle; read takes destination, byte count and handle, advances
the cursor and returns the count; close still takes its handle despite its empty
body. The error notifier accepts one error code. A missing setup instruction alone
does not establish a missing argument.

Only three register differences remained in the header-signature comparison. The
existing data symbol was a signature string, while the candidate declared it as a
scalar word. Changing only that declaration to a byte array and reading its first
word through the native word view gave **15 to 0**. This is the isolated measured
comparison. Commuting the comparison operands alone stayed at 15. Adding `-g3`
scored 175, adding scheduling differences without resolving the signature registers.

The word view relies on the actual marker's verified word-aligned address, sufficient
readable storage, native byte order and the pinned compiler's effective-type and
aliasing behavior. It is a reconstruction of a native format operation, not a
portable C recommendation: an arbitrary character array need not be suitably
aligned or permit such a typed read. Do not generalize this case into a generic
cast-insertion repair. Recover the data object's real role and compiler assumptions
before using a different declaration or view to explain register allocation.
