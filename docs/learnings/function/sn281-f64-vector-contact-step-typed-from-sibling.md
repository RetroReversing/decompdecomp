---
title: f64 contact step on three-double records: typed from its matched sibling, two edits from exact at the first compile; m2c's typed draft closed by rules (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mfp32
evidence: verified
date: 2026-12-25
---

A 356-instruction leaf-like function with one call, all f64: a relative velocity as a cross product plus a member (`mul.d`, `sub.d`,
`sdc1` to the frame, `add.d`, `sdc1` again), an early exit on `c.lt.d`, three record vectors stepped back by `f * v`, an
impulse, one call with a frame vector's address, the vectors stepped forward, three derived points. A matched
510-instruction function of the same file calls the same helper and holds the same steps.

The saved best was m2c's untyped draft (12070) with frame scalars; it had also lost the whole vector at `0x10($sp)`, which m2c
takes for the outgoing-argument area. Not tuned. The function was written once from the target with the sibling's record type
and vector macros. Isolated judge, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float`:

| source | -mfp64 | -mfp32 |
| --- | --- | --- |
| typed, `rec = &recs[index];`, `d = DOT(arm, arm); k = n / (d * S + 1.0); d = -k;` | 2361 | 395 |
| the table's address in a local first, `recs = T; rec = recs + index;` | | 65 |
| also the dot product, its scaling and the quotient all in one variable, `k = DOT(arm, arm); k = k * S; k = n / (k + 1.0); d = -k;` | 1887 | 0 |

The app's judge accepted it under a per-function `-mfp32` profile.

`-mfp32` can be read from the target: an f64 parameter that arrives in `$a2`/`$a3` is built with `mtc1 $a3, $f10; mtc1 $a2, $f11`.
Under `-mfp64` the compiler stores the pair to the frame and loads it with `ldc1`, and the frame is 8 bytes larger.

Spellings of the quotient, the rest exact (-mfp32): `k = DOT * S; k = n / (k + 1.0); d = -k;` 0; the quotient negated in the same
variable, `k = -(n / (k + 1.0));`, 40; the dot product alone in `d`, 20; the dot product and its scaling in
`d`, 40; `k = k + 1.0;` as a step of its own,
125; everything in one expression, or the negation inside it (`d = -(n / (k + 1.0));`), 360. So the quotient and its
negation are two variables, and the product is made in the quotient's.

From m2c's own draft with typed records (the frame scalars written as vectors, the lost vector restored: 10815) library rules
alone reach 0, one best child a step: `m2c_vector_component_temp_read_back` twice, `sunk_vector_z_update_back`,
`element_address_array_base_local`, `m2c_float_member_temp_reread`, `vector_member_updates_xyz_order` and
`float_divisor_product_into_quotient_first` (decomp-repair #5650). m2c's order inside such runs is the scheduler's
(`.x`, `.z`, `.y`; a `.z` update seven lines late): the source has them x, y, z.

Worse alone: rereading the record's members before the sunk `.z` update is moved back (3365 -> 4490, then 785 once it is).

What is one function: the scores. What was controlled: each row above changes one thing in an otherwise exact source.
