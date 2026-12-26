---
title: A u32 conversion stored in both arms is one store, and a field store above an inline sqrtf reloads the fields read after it
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Two N64 functions of one game (179 and 53 instructions), both under KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`.

**A float-to-unsigned conversion stored to a byte.** The target has `c.le.d; bc1tl; trunc.w.d; mfc1; sb` in one arm and
`trunc.w.d; mfc1; lui 0x8000; or; sb` in the other. m2c writes the store in both arms, `*p = (u8) (s32) t;` and
`*p = (s32) (t - K) | 0x80000000;`. Written out like that GCC drops the `lui; or`, because a byte store does not need the
top bit. The source is one store, `*p = (u32) t;`, where the conversion is expanded whole. A value added when an integer
is negative (the pool double is 2^32) is likewise `(f32) u` of a `u32`.

- Saved best 630: the first ladder as `(u32)` 330, the second alone 620, both 10.
- The last two rows were a `cvt.s.d` into `$f2` before a call: `v = f((f32) (E) - 90.0f);` is `v = E; v = f(v - 90.0f);`, the
  result's local already holding the argument (10 -> 0, alone 630 -> 620).

**A field store above an inline `sqrtf`.** The target has `sqrt.s; c.eq.s; bc1t` with a field's `swc1` in the branch's slot, no
saved float register, and an `lwc1` of a field stored a few instructions earlier. The draft kept the second value in a
local and stored it after the `sqrtf`. The source stores it where it is computed: the store may change the other
field, so that field is loaded again.

- Saved best 651 -> 0 by moving the one store up and dropping a search's `(void)&x;`.
- The store between the sum and the `sqrtf` (below the other field's read) is not enough: 661, or 455 without the `(void)&x;`.
- A matched neighbour ended in the same statements; its C was exact at the first compile.

All scores are from the isolated judge, and the app recorded both functions at 0. The edits were undone and recovered by
decomp-repair rules `unsigned_conversion_ladder_stores`, `float_argument_staged_in_result_local` and
`float_field_store_before_sqrt_call`. One function each: the shapes are GCC's, the frequency is not known.
