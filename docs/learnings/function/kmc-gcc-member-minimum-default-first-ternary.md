---
title: a staged minimum of two members is the MIN macro with its default arm first
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Three 97-instruction N64 functions in a row, one shape with other constants: they take the box of a wall, its sizes and
its lower corner, and place an effect at every step of a grid over it. All three were saved at 3576 and are now exact.

The signs in the target: for each corner coordinate the kept member is read twice, as a word for the compare and as a
halfword for the store (`lh; lh; lhu; slt; bnel; move`), and the frame is 0x40 bytes larger than the locals need. The
unused frame room is not an array: the conditional expressions' own temporaries take it.

The source changes, with the app's score:

- `v = p[2]; if (p[5] < p[2]) { v = p[5]; } s[0] = v;` as `s[0] = p[2] <= p[5] ? p[2] : p[5];`, three times:
  3576 -> 1825.
- The position's three halfword scalars as one three-element local: 490.
- `w = a; if (a < b) { w = b; }` as an `if`/`else`: 60. `w = b <= a ? a : b;` does the same.
- The callee's prototype with `f32` arguments (`-1.0f, 12.0f`) where the draft passed their bits as words: 0.

The order of the arms matters: `p[5] < p[2] ? p[5] : p[2]` loads the two members the other way round. For the maximum, `a < b ? b : a` gave 210, `b < a ? a : b` 710 and
`b > a ? b : a` 430, with everything else exact.

Writing the sizes as `(a - b) > 0 ? (a - b) : (b - a)` or as m2c's `if` made no difference, nor did `for` or `while`.

decomp-repair rule `member_minimum_default_first_ternary` carries the first edit; `out_vector_scalar_homes`,
`default_into_else` and `float_argument_prototype` had the others.
