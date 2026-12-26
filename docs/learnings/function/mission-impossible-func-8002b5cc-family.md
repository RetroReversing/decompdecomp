---
title: The SDK's look-at highlight on constant axes, and the three drawers around it (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

Four neighbours of mission-impossible, all exact: func_8002A904 (356 instructions, 12248 -> 0), func_8002AF68 (409,
15982 -> 0), func_8002B5CC (320, 9164 -> 0) and func_8002BACC (229, 13555 -> 0), without a profile change.

The source change, and the measured result before and after (scores, the judge used):

- func_8002A904 is guLookAtHiliteF cut down to constant axes: the look, right and up axes stay nine named locals set to
  0, 1 and -1 behind the identity call, up declared first, and the light bytes are the SDK's FTOFRAC8. m2c's draft
  reaches 0 by rules alone: sdk_look_at_constant_axes_named_locals 6585, sqrtf_nan_fallback 2815,
  m2c_sdk_signed_fraction_bytes 75, merge_disjoint_temporaries 0.
- func_8002AF68 calls it through the SDK's fixed-point wrapper as a `static inline` with its own `f32 mf[4][4]`
  (4617 -> 1780), then reads the highlight through `(HILITE + INDEX)->x1` (0).
- func_8002B5CC computes the two products of the stepped tick right behind the step, above the vertices (2035 -> 1465);
  see the finding "an inline forwarder keeps a frame matrix's address out of a saved register".
- func_8002BACC is a plain gDPLoadTextureBlock of an RGBA32 texture on one packet cursor: 460 at the first typed
  compile, 0 with the cursor read before the texture pointer's NULL.

Failed experiments that would otherwise be repeated:

- The look-at function with its axes as literals: 17698 (GCC folds them away). With the SDK's full translation sums: 8466.
- The library's search from m2c's draft of func_8002B5CC stops at 6384: the packets and records have to be typed first
  (on the repair list).

What is controlled evidence and what is one function:

Four functions of one game, judged by its own compiler. The wrapper and the constant axes are SDK source, so other games
with KMC GCC 2.7.2 and a trimmed look-at should show the same shape.
