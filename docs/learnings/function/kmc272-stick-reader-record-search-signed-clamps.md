---
title: A controller stick reader is a break search over the SDK's pad records and two signed clamps
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 63-instruction N64 function that finds the first pad without an error and returns its stick, each axis held to -80..80.
m2c's draft (a `goto` loop over a masked `s32` counter, three `char` arrays read at `i * 6`, `u8 *` parameters) stood at 1250.
Written with the SDK's six-byte pad record it was 0 at the first compile: `for (i = 0; i < n; i++) { if (pads[i].errno == 0) break; }`
with a `u16` counter, `if (i < n && pads[i].errno == 0)`, `s8 *` parameters and `if (*p < -80) *p = -80; else if (*p > 80) *p = 80;`.
A clamp written as a nested conditional expression is 1945.

A record is not needed: the three arrays declared `extern u8 T[][6];` are exact too. Two conditions are: `u8` and not `char`
elements, since `char` is signed here and the test becomes `lb` (400), and `s8 *` parameters (300 with `u8 *`).

decomp-repair, from the draft, judged after each step: `goto_table_search_rechecked_for_break` 1120,
`flat_table_row_subscript` 710, `char_table_loaded_unsigned_u8` 310, `comma_reassigned_value_else_if` 300,
`signed_read_byte_pointer_parameters` 0 (#6599).
