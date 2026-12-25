---
title: IDO 5.3, a non-leaf's 1.0f loses $f0 to a two-armed float local by its priority; three comparisons in one empty test give it back, and `x = 2; x *= e;` keeps a doubled product's mul.s with the constant loaded first
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-25
families: [ido_unit_constant_priority_tests, ido_float_two_compound_product, ido_float_fields_read_before_scaled_halfword_stores, m2c_constant_stores_below_converted_stores]
---

What the function (or case) looked like and the exact compiler and flags:

A 165-instruction N64 fading-sprite update (the flags above). It works out a float `t`, picks a fade-in and a
fade-out factor in two-armed ifs (each has 1.0f in one arm), writes three or four colour halfwords scaled by
255.0f, and keeps 1.0f in one float register over the whole first half. Every score is fast_judge's with ido-5.3;
the C came from m2c's draft at 5149.

Two separate obstacles at the end:

1. The target has 1.0f in `$f0` and the picked value in `$f2`; ours had them swapped (14 rows, 70).
2. `2.0f * (1.0f - t)`: the target keeps `mul.s` and loads 2.0 before the subtraction
   (`lui $at, 0x4000; mtc1 $at, $f10; sub.s $f4, ..; mul.s $f2, $f10, $f4`).

The rule (1), read from the listing build of uopt (`-zdbug:5` and `6`): a non-leaf colours its ranges highest
priority first, uses over size (see `finding/ido-uopt-register-priority-and-order.md`). The picked value has 3 uses
over 2 blocks, 1.5. The constant has 6 uses over size 4, 1.25, so the picked value is coloured first and takes
`$f0`. The constant needs more uses in blocks it already spans. An empty test emits nothing but also adds one block,
which takes size 4 to 5, so the number of comparisons in the one test decides:

| after `t = ..;` | constant's uses / size | priority | 1.0f |
|---|---|---|---|
| nothing | 6 / 4 | 1.25 | `$f2` |
| `if (t > 1.0f) {}` or two comparisons joined by a bitwise or | up to 8 / 5 | up to 1.4 | `$f2` |
| `if ((t > 1.0f) \| (t < 1.0f) \| (t == 1.0f)) {}` | 9 / 5 | 1.6 | `$f0` |

(The table was read with the C++ front end over the same source shape; the judged C gave the same outcomes.)

The source change, and the measured result before and after (scores, the judge used):

- Colour fields read into four locals before the scaled stores: 5149 -> 1356.
- The picked minimum written as a conditional in the product: 611 -> 244. The last field's store moved into both arms
  of its if: 244 -> 109.
- The three-comparison test: 70 without it, **0** with it, all else equal.
- `x = 2; x *= 1.0f - t;`: 15 -> **0**, all else equal.
- A pool constant times a difference, `K * (A - t)`, wants K loaded first too: K declared as an array and read as
  `K[0]` gives it (80 with the scalar, 0 with the array).

From the untouched draft the library now gets there by itself (prove_chain.py, every family): the four rules of
RetroReversing/decomp-repair#5728 take 5149 -> 637, then default_into_else 270, carried_store_arms 164,
m2c_field_record_view 104, scalar_global_read_as_record_member 20, ido_spill_home_order 0.

Failed experiments that would otherwise be repeated:

- For the doubled product, all else equal: `2 * (1.0f - t)`, `2U *`, `(f32) 2 *`, `(1.0f + 1.0f) *` and
  `(1.0f / 0.5f) *` all give 15 (right instructions, the subtraction first). `x = 2.0f; x *= ..` folds to a sum (930);
  `2.0 *` in double 835; an inline helper 1025.
- For the constant: separate or shared locals for the two picked values, ternaries against ifs, inline setters,
  declaration and initialisation order, `do { } while (0)`, `if (1) {}`, an empty `goto`, and empty tests that do not
  read 1.0f all leave the swap.
- ido-7.1-ncc (C++ syntax) gives obstacle 2 from `2.0f * (1.0f - t)` as written, but its as1 ends the function with
  `bc1fl; move $v0, $v1` where the target has 5.3's `bc1f; nop`.

What is controlled evidence and what is one function:

- One function matched (isolated judge). The priorities and the ablations above are controlled on that function.
- The three-comparison test is scaffolding: nothing says the source had it. The original was probably C++ compiled
  with the 5.3 back end, and what gave the constant its uses there is not known.
