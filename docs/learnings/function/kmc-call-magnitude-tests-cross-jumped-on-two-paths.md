---
title: The absolute value of a call tested on two paths, m2c's gotos into both arms of an if/else, and a sum in its own local (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 430-instruction N64 function that keeps two actors apart (guards, a radius each, a centre each, then the move vector
turned round the other actor). The saved best (7987) was m2c's draft.

`#define ABS(x) ((x) < 0.0f ? -(x) : (x))` on a call evaluates the call twice: `jal f; c.lt.s` with zero, then `jal f`
again in each arm. The source was

    if (body->blend != 0) {
        if (ABS(f(body->anim)) < 1.0f && ABS(f(body->anim2)) < 1.0f) { return 0; }
    } else if (ABS(f(body->anim)) < 1.0f) { return 0; }

GCC cross-jumped the last test of both paths, so the first path jumps into the middle of each arm of the second one
(`j` with the argument's `lhu` in its slot), and m2c writes labels in both arms and two argument locals.

From the draft, by decomp-repair alone (new rules in bold):

| step | score |
| --- | --- |
| `frame_float_vectors` | 7987 -> 3357 |
| `sqrtf_nan_fallback` | 2597 |
| **`condition_bit_magnitude_test`**: `if (x < 0) { c = -x > K; } else { c = x > K; } if (!c)` is `if (!(ABS(x) > K))` | 2447 |
| **`shared_magnitude_call_arms_to_tests`**: the ladder above | 977 |
| **`repair_split_default_web_rejoined`**: a search's `__repair_v_1`, read unset where the arm that sets it is skipped | 595 |
| `m2c_suffixed_webs_one_local`: one pointer local for `temp_s0` to `temp_s0_5` | 0 |

Written once from the target with typed records: 420 at the first compile, then two edits.

- `xori $v0, $a0, 0x14; beqz` between pairs of equalities or-ed together (`(id == 0x2F || id == 0x17) || .. || (id == 0x18
  || id == 0x19)`): `(id == 0x14 || id == 0x14)`, a pair like the others (420 -> 20). A single `id == 0x14`, `!(id ^ 0x14)`,
  `(id == 0x14) != 0` and a `u8` cast all give `li; beq`; m2c's `(t ^ 0x14) == 0` on a word copy of the id is exact too.
  Whether the game had the pair twice is not known.
- `sqrt.s $f2` for `$f4`: `r1 += r0;` and later reads of `r1` as `r = r1 + r0;` (20 -> 0). The compiler's dump shows a preference for `$f2`; probably the later `r + 1.0f`, which goes there,
  gave it to the shared variable. Ten spellings of the square root's statement compiled alike;
  the library had no such child (1637 judged), now `float_accumulated_sum_own_local`.

The four pairs of equalities need their brackets: the flat `a || b || c ..` chain pairs other neighbours (2540).
