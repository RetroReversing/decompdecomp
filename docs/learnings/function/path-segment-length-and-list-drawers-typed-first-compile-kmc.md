---
title: Path-segment lengths and two list drawers, typed from the target (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Four N64 functions in two source files, all near-misses in the thousands. Each was written once from the target with typed records.

- **87 instructions, 2532 -> 0 at the first compile.** `swc1 $f12, 0x10($sp)` / `0x14` / `0x18` with no reload, beside the
  same values as a call's float arguments, is a frame vector: `v.x = ..; v.y = ..; v.z = ..; f(v.x, v.y, v.z)`. m2c drops the
  stores and passes the triple twice. The NaN test and call after it is `sqrtf` inlined. From the draft: decomp-repair
  `call_float_triple_frame_vector` (2532 -> 1112), then `sqrtf_nan_fallback` (0).
- **148 instructions, 3129 -> 1 at the first compile** (then `M_PI` in full: 0). `trunc.w.s; mfc1 $s2` straight after the
  length is an integer local set there, `len = sqrtf(..);`; converting it at its use keeps a float in `$f20` across the calls.
  From the draft: `sqrtf_nan_fallback` 1989, `float_result_truncated_before_calls` 350, then two older rules to 0.
- **167 instructions, 2089 -> 140 -> 60 -> 0.** One `s16` counts the first loop, is halved, zeroed, and counts the second;
  `half` is `s16` too (as `s32` it is stored before the loop's entry test, 205). `i = 0;` stands before the halving. The row is
  `y = (n - half) * 10 + 0x7F` with `y - 7` and `y + 2` in the box call (as `* 10` and `+ 0x78`: 305). The last three saved registers (60)
  need the weight of a `do { } while (0)` around the colour setter, written as a macro on all its calls. More than twenty spellings of the
  flag or its test without one gave 60 or worse. Rules: `scaled_local_constant_folded_into_set`,
  `guarded_second_count_reuses_first`, `halved_halfword_count_own_width`.
- **157 instructions, 7574 -> 0.** The final call after an `if`/`else` stood in both arms, though the target holds it once
  (cross-jumping). Written once after the join it left nine register rows (45), and only with an invented `w = 0x74;` in each arm.
  A saved register loaded with the same constant in both arms and read after the join is the sign. The chain gets there from the
  draft with `signed_byte_prototype_minus_one_unsigned`, which now reads every negative byte literal.
