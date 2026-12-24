---
title: sn inline double vector fill member copy order
kind: function
compiler: SN64 GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 226-instruction N64 routine that walks a ten-bit mask and fills one record per set bit: a `switch` on the loop
counter gives two small integers, then four 3-vectors of doubles are written (one computed, three sharing its x and z
with a different y). The values are in even registers only, so the flags are the project's with `-mfp32`.

The source change, and the measured result before and after (scores, the judge used):

The app's judge, 4120 best kept, then exact with a typed rewrite: records, `while (1) { if (i >= 10) break; }`, the
bit mask as an `s16` local tested with `< 0`, the `D[i] = 0` store both arms ended with written once after the `if`,
an `s16` parameter, and a `static __inline__` helper that writes each vector x, y, z in turn, with every later vector
reading x and z from the FIRST one. Reverting one at a time from the exact source: `s32` mask with `& 0x8000` 2350;
`(s16) bits < 0` on an `s32` local 1745; `for (i = 0; i < 10; i++)` or `while (i < 10)` 690; the store in both arms
2410; `p2 = p1, p3 = p2` member copies 2780; `s32` parameter 120.

The first statement order tried for the helper scored 2325, and random move-anywhere reordering (dependency-valid,
equal scores accepted) went 2325 -> 1320 -> 990 -> 35 -> 0. The final source is the plain x, y, z order again, once
every copy read the first vector.

Failed experiments that would otherwise be repeated:

Chained assignment (`p3.x = p2.x = p1.x = pos.x = v`) gives one register and no `mov.d` copies (3160 at best).
Inline vector setters taking (x, y, z) scored 3805 to 6475. Locals for x and z inside the helper scored 3015 to 4290.

What is controlled evidence and what is one function:

One function. The loop form, the parameter width and the store placement are already library families
(`for_loop_test_at_top`, `entry_parameter_clobber`, `chain_tail_hoist`); the mask retype and the copy source are the
rules `shifted_mask_local_s16` and `member_copy_from_origin`.
