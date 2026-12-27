---
title: IDO places an unsigned-halfword table copy closer to the frame base when a root pointer local is removed
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-27
---

A 45-instruction N64 display update copies a three-word table to its frame
and indexes its unsigned-halfword view with the difference of two signed
values. The native code writes a full double before calling a helper with
one unsigned byte. The saved draft scored 868 with a single-precision
store and three extra call arguments.

A word-aligned aggregate, the full double store, and the correct helper
signature restored the native operations at score 988. Reading the two
signed indices through the just-published child global instead of the child
local brought the score to 3. The remaining rows were the stack adjustment
in each epilogue direction and the table address. The frame was 0x30 and
the table offset was 0x24.

Reading the root global directly at the child publication and the double
store removed the root pointer local. The compiler used one root load, a
0x28 frame, and the target table offset 0x1c. The app verified 0. Inlining
the signed-difference index also changed allocation and scored 545. A
register declaration for either scalar local and moving the locals into
an inner block did not correct the frame.

These measurements isolate both local choices in one function. The two
uses of the root are in a straight-line region with no calls, escapes, or
writes to the root pointer. Check those conditions before replacing a
cached pointer with fresh global reads.
