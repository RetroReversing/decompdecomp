---
title: IDO 5.3 -O2 vertex colour blend: float parameters scaled in place beside saved copies, and an element address uopt must not strength-reduce
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

- `aero-fighters-assaul/func_8020D790` (0x8020D790, 250 instructions): a loop over 16-byte vertices that converts three colour bytes to HSV, blends
  them towards a target colour and converts back. It is not a variadic setter, though the unsigned byte stores made its draft look like one.
- Recorded as `ido-7.1`, exact only under `ido-5.3`: the same C scores 4862 under 7.1. Its matched sibling `adjustVertexColorsHsv` is 5.3 too.
- Before the loop the target works out `(1.0f - scale) * target` once and keeps it twice: `swc1 $fv0, 0x98($sp); .. mov.s $fs5, $fv0`, and for the
  others `swc1 $fa1, 0xD4($sp)` and `swc1 $fs0, 0xD8($sp)`, which are the parameters' own homes. In the loop `sll $t6, $s1, 4; addu $s0, $t6, $s4`.

The source change, and the measured result before and after (scores, the judge used):

- Saved best 4846. The two arms read different names for the same product: the flagged vertices read the parameters, scaled in place, and the others
  read locals. `hueAdd = hueInv * hueTarget; .. hueTarget = hueInv * hueTarget;`. Typed C (fast_judge, `ido-5.3`):

| C | score |
|---|---|
| the products written in both arms, as in the sibling | 7084 |
| the locals and the scaled parameters | 31, only the frame (8 bytes) |
| and `1.0f - hueScale`, `1.0f - satScale` in locals, each used twice | 0 (then the app) |

- Any one more used local fills the frame: naming `1.0f - cube`, `1.0f - valScale` or the square is 0 as well, so the bytes don't say which it was.
- The element address: with a word parameter `(i * 0x10) + arg0` makes uopt keep a second counter (`addiu $s2, $s2, 0x10`) and test the loop on it.
  `(i << 4) + arg0` and `&arr[i]` on a pointer to the 16-byte record both stop that (4451 -> 21).
- From m2c's untouched draft by the library (decomp-repair #5797, with shipped families): 18124, `m2c_float_unsigned_byte_store` 8289, two small
  steps 8129, `m2c_unsigned_to_float_ladder_fold` + `m2c_scaled_parameter_beside_saved_home` + `m2c_loop_element_product_as_shift` in one combined
  step 5695, `m2c_ido_guarded_ne_do_while_for` 3273, `m2c_scaled_parameter_beside_saved_home` 2374, `m2c_temps_written_in_place` 1763,
  `m2c_unsigned_float_local_in_quotient` 91, `ido_sp_declaration_order` 70, `independent_statement_swap` 21, `ido_sp_declaration_order` 0.

Failed experiments that would otherwise be repeated:

- `u8 *` plus `i * 0x10`, `&arg0[i * 0x10]` and a row of `u8 (*)[0x10]` keep the second counter (4836). `&((u8 (*)[0x10]) arg0)[i]` drops it but adds
  the base first (`addu $s0, $s4, $t6`), one row off.
- `arg4 *= 1.0f - arg7;` multiplies the other way round (5): write `arg4 = (1.0f - arg7) * arg4;`.
- The shift, the `for` and the folded conversions each score worse alone after the byte stores (8289 -> 9418, 10784, 9480).
- With `independent_statement_swap` offered from the start, the greedy chain takes small steps and stops at 7940 (before the quotient rule was
  written). Run the structural families first.

What is controlled evidence and what is one function:

- One function for the 0. The sibling's draft goes 14533 -> 7275 with the same rules, under its own 5.3 profile.
