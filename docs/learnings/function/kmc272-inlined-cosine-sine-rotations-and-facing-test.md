---
title: Rotation matrices, a 2D rotate, a facing test and a heading from the file's own inlined cosine, sine, arc cosine and normalise
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: five neighbouring N64 functions of 141 to 275
instructions with saved bests of 2487 to 7052. Each repeats a block: `c.lt.s` against 0.0f and a loop of `add.d`, a loop of
`sub.d` behind `c.lt.d`, two `mul.d`, `trunc.w.d` twice with `lui 0x8000; or`, `jal coss; andi $a0, $a0, 0xFFFF`, then
`cvt.d.w; mul.d; cvt.s.d`. That block is a matched function of the same file, inlined. `sqrt.s; c.eq.s; bc1t; jal` is the
compiler's own `sqrtf`.

The source change, and the measured result before and after (scores, the judge used): typed C from the target with the
matched neighbours as `static inline` helpers, f64 constants as literals; isolated judge first, then the app.

```c
static inline f32 cosine(f32 a) {
    u16 i;
    while (a < 0.0f) { a += 6.283185307179586; }
    while (a > 6.283185307179586) { a -= 6.283185307179586; }
    i = a * 65535.0 * 0.15915494309189535;
    return coss(i) * (1.0 / 32767.0);
}
```

- Facing test, 4203 -> 0 at the first compile: guard `return 1`, a normalise helper that takes two addresses, then
  `if (dx * x + dy * y > cosine(angle * PI / 180.0))`, the dot product on the left (it is made before the call).
- Heading, 2487 -> 0 at the first compile: the clamped arc cosine helper on `z / sqrtf(z * z + x * x)`, one negate.
- Rotation matrix, 5850 -> 0 at the first compile: `c` and `s` in locals, then sixteen `*m++ = v;`. Subscripts instead of the
  stepped pointer: 4885.
- 2D rotate, 7052 -> 0 at the second compile: both results in locals before the two stores. One double differed, and the degree
  constant was the literal `0.01745329`, not `PI / 180.0`: read the word with `read_data`.
- Scaled rotation matrix, 6075 -> 265 -> 0: each of `cosine(a)` and `sine(a)` times the scale in its own local, then the whole
  body in a `static inline`
  (docs/learnings/finding/kmc272-param-copy-scheduled-past-constant-whole-body-inline.md).

Three saved bests could never have matched: one negated twice, one wrote 15 of 16 elements with the cosine in the sine's place,
one took the wrong operand order. Count the stores and branches against the target before tuning.

Failed experiments that would otherwise be repeated: `prove_chain.py --families all --combine 8` on the facing test's saved
best stalled at 1162; from m2c's draft of the matrices at 3800 and 4025 (the heading's draft reaches 0 by itself). The missing
steps are now decomp-repair #6846's rules (`m2c_matrix_cursor_chain_postinc`, `float_copy_below_scaled_call_result`,
`compared_dot_product_before_scaled_call` and four more): the first matrix goes 8492 -> 0 and the facing test 4203 -> 0 with
them, the rotate from its draft 6762 -> 0.

What is controlled evidence and what is one function: the app accepted all five. The rules' steps were each measured alone.
