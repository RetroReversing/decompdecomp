---
title: Two squared distances, one per arm, whose float-to-unsigned conversions share a tail: m2c's goto ladder is a `(u32)` cast in each arm (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 294-instruction N64 function that walks a list of object pointers in a loop, stores each object's squared distance in
a `u32` field and acts on the near ones. An `if` picks how the distance is formed (a box's centre, or the object's own
position), and both arms end in the inline conversion of a float to an unsigned word: `c.le.s` against `0x4F000000`,
`sub.s`, `trunc.w.s`, `or` with `0x80000000`. GCC cross-jumped the two conversions, so the first arm has only its
compare and subtraction (`bc1f` into the second arm's `trunc.w.s`, `j` with the `sub.s` in its slot).

m2c's draft (saved best 5375) writes that as `if (f >= 2147483648.0f) { g = f - 2147483648.0f; goto H; } goto L; }`
with both labels inside the second arm's ladder. The source is one plain conversion an arm:
`if (c) { ..; p->dist = f; } else { ..; p->dist = f; }`.

Measured with the isolated judge, the exact ones confirmed by the app:

- From the draft, with decomp-repair: `frame_float_vectors` (the scalars at `0x10`/`0x18` and `0x20`/`0x28` of the frame
  are the x and z of two three-float vectors whose y is never set) 5375 -> 4138, `goto_backward_loop` -> 1811, then the
  shared ladder as two casts -> 0 (new rule `m2c_shared_unsigned_ladder_arms`; alone on the draft 4905). The library
  had no form for a ladder split over two arms.
- Written once from the target with typed records: 895 at the first compile. Stepping the list pointer before the
  counter in the `for` header (`list++, i++`, the order of the target's two `addiu`) gave 125, a local for the box
  pointer read four times gave 770, both 0.

What changes nothing here, so need not be searched: m2c's `v = (f64) n; if (n < 0) v += D;` against `(f32) (u32) n` (its
`D` is the 2^32 in the pool), and its `goto` ladder for `dy < 0.0f ? -dy < 150.0f : dy < 150.0f` with the pointer's step
copied into an arm against the conditional with one step: all compiled to the same instructions.

The conversion rule is one function's evidence; that the three spellings above are equal was measured on it only.
