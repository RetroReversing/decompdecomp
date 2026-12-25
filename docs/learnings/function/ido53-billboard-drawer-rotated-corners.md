---
title: IDO 5.3 -O2, a billboard drawer with rotated texture corners is exact when written as eight plain sums; m2c's product names, not the arithmetic, kept it in the thousands
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function looked like: a 556-instruction N64 function that draws one textured quad. It looks an image up by a
sequence or texture id, turns the four texture corners about the image's centre when the angle isn't zero, exchanges them
for a flip in s and in t, scales a matrix, and either loads four stored vertices or appends new ones. The float part is
eight conversions to `u16`, each IDO's inline ladder (`cfc1; ctc1; cvt.w.s; cfc1; andi 0x78`, 2^31 from `lui $at, 0x4F00`).
The recorded profile was `ido-7.1`; the saved best stood at 3565 there and 2430 under `ido-5.3`, after 115 attempts.

The source change, and the measured result (standalone judge):

| source | ido-7.1 | ido-5.3 |
|---|---|---|
| the saved best (m2c's names, `(u16) (u32)` casts, 45 locals) | 3565 | 2430 |
| typed C from the target: records for the object and the image, `s0 = -w * cs + h * sn + w;` and so on | 1259 | 4 |
| the same with the word id declared first and the image pointer last | 1255 | 0 |

What each part of the target said:

- **The compiler.** The closest matched neighbours were `ido-5.3`, and the first typed C had 251 register rows under 7.1
  and none under 5.3.
- **The corners.** `u16 s0 = -w * cs + h * sn + w;` with no cast and no name for a product. IDO shares the products and spills
  them to unnamed slots below every declared local (`0x38` to `0x58($sp)`, under the matrix at `0x60`). A declared local for
  one takes a frame word above them.
- **The width.** `w = tex->width * 16.0f;` with a `u16` member gives `mtc1; bgez; cvt.s.w` and the 2^32 fix-up in plain C, so
  that ladder on an unsigned halfword is not a sign of C++.
- **The flips.** `if (flip) { t = a; a = b; b = t; .. }` with one `u16` temporary for all four exchanges. IDO lifts the first
  pair's loads above the branch, which m2c drafts as a temporary read before the test.
- **The arms.** `else { id = 0xFFF; }` and `else { z = 0; .. }`: written as defaults before the `if`, the first loses the
  target's `b` (110 points).
- **The last four rows** were the image pointer's slot, `0x5C($sp)`: declared after the matrix.

From m2c's draft (34475 under `ido-5.3`) decomp-repair #5819's rules reach 0 with existing families:
`m2c_unsigned_to_float_ladder_fold` 33719, `m2c_float_expression_unsigned_conversion` (widened) 10757,
`overridden_default_into_else_arm` 10582, `field_pointer_local_read_again` 5234, `m2c_unsigned_float_scale_local_inline`
2897, `m2c_rotated_corner_products_unnamed` 1419, `m2c_slot_exchanges_one_temp` 985, `m2c_halfword_id_or_none_word_local`
267, then the callbacks and frame rules 253 and `ido_sp_frame_gaps`, `statement_slide`, `ido_spill_home_order` 0.

What failed on the way:

- The conversions before the ladder fold score 7315, after it 10757, so one greedy run takes them first and stalls at 4210.
  Run the ladder fold alone first.
- With m2c's temporary for the stored vertex index (`t = p->n; if (t != 0) { f(t - 1, 4); }`) the frame rules stop at 118.

What is controlled and what is one function: the two compilers and the declaration order were each compared with the rest
unchanged. The rest is this one function.
