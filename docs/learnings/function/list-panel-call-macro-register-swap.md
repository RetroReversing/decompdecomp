---
title: centred list panel swaps saved registers between the text row and the row count (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

A 98-instruction N64 drawer: draws a box, counts a NULL-terminated string list (moving the first row up 6 per
entry), then draws each string 12 lower than the last. The recorded profile was KMC GCC 2.7.2; the typed rewrite
belongs to SN GCC 2.8.1.

The source change and result: a typed rewrite (a two-word record for the colour, `char **` list, `for` loops over
array indexes, `s16` coordinate parameters in the callee prototype) scored 55: every instruction right, the row
and the count in each other's saved registers (global.c priorities 0.75 and 0.77). Writing the box call as a
`do { ... } while (0)` macro that centres it (`(x) - ((w) >> 1)`) is byte-identical (0); the family
`run_weight_scope` finds it in one step. The m2c draft also reaches 0 under this profile with the existing families
(`prove_chain.py --max-judged 1000`, six steps, including `pointer_byte_step` for m2c's cursor step).

Failed: a `static __inline__` helper for the box (175, argument loads reordered), `w`/`h` locals (175), the row step
in the `for` increment (530), and `while` or comma spellings of the count loop (55, no change).

One function: a controlled comparison of spellings on this one target.
