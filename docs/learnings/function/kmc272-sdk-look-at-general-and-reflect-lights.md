---
title: The SDK's look-at with any up vector, and its reflection lights, exact from the published body (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Two neighbouring N64 functions with three `sqrt.s; c.eq.s; bc1t; jal sqrtf` each, saved bests in the thousands (4340 and 4887).
Both were 0 at the first compile once written from the SDK (the app's judge). The sibling with the up vector fixed at (0, 1, 0)
is in kmc272-fixed-look-at-matrix-column-stores.md.

- **Fixed-point look-at (225 instructions).** `len = -1.0f / sqrtf(..)`, `xLook *= len` in place, right = up x look with the up
  vector an integer record `W3 *up`, up = look x right, then `m[i][j] = v * 4096.0f + 0.5f`. Store order: columns right, up, look
  give 0, with the zero column first, second or last; right, look, up 2592. The saved best stored three components at wrong words.
- **`guLookAtReflect` without the matrix (264 instructions).** Lights as two 16-byte records, the up vector's parameters reused
  for the second cross product, `-1.0 / sqrtf(..)` then `1.0 / sqrtf(..)` as double literals (all three 1.0: 865), and
  `FTOFRAC8(x)` with float literals, `((x) * 128.0f) < 127.0f ? ((x) * 128.0f) : 127.0f`. The 0x80 bytes go through an unsigned byte
  (`s8 *` 150).

From worse C, scores of the library's steps:

| start | steps |
|---|---|
| reflect, m2c's draft made compilable, 16096 | `float_quotient_triple_normalised_in_place` 10492, `m2c_sdk_signed_fraction_bytes` 5292, `double_literal_global` 3628, `look_at_up_vector_in_parameters` 150, `m2c_byte_store_full_mask_unsigned` 0 |
| look-at, best with its stores put right, 2971 | `float_quotient_triple_normalised_in_place` 0 |

What only pays together: normalising in place, one length local for all vectors, and a split `v = a; v -= b;` joined again (135
for the first alone, 105 with the second, 130 with the third, 0 with all). From the look-at's untouched best the same step is
worse (4340 -> 7281), because of its wrong stores: put a matrix's stores right before anything else. In the reflect function the
up vector in locals of its own costs 3000 points (3178 against 150), so look for parameters the function no longer needs.

decomp-repair #6552, #6587.
