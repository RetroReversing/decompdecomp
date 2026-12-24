---
title: sn281 head test counted loop
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: controlled
date: 2026-12-24
---

A 74-instruction N64 function: a loop over 100 records of 0x5C bytes (a guard on each record's kind byte and a global
count, two calls in one arm), then a second loop calling a function on each record. `sn-n64-281 -G0 -mips3 -O2 -mgas
-meb -mcpu=VR4300 -mhard-float -mfp64`. The target has the first loop's `slti; beql` at its head and a `j` back to it,
and still hoists the count global's `lui` into a saved register before the loop.

Source change (the app's judge and the isolated judge): the first loop from `for (i = 0; i < 100; i++) { BODY }` to
`i = 0; for (;;) { if (i < 100) { BODY i++; continue; } break; }`, 440 -> 0 with nothing else changed. Library rule
`counted_for_head_test_endless`.

Failed experiments that would otherwise be repeated: `for (;;) { if (i >= 100) { break; } .. }` and `while (i < 100)`
are rotated like the `for` (the same score); a `label: if (i < 100) { .. goto label; }` loop keeps the head test but
loses the hoisted `lui` (1864 against 440). Writing the second loop the same way too is worse (480). The same function
under its old KMC GCC 2.7.2 profile stayed in the thousands with these sources.

Controlled: the loop forms above, on this one function.
