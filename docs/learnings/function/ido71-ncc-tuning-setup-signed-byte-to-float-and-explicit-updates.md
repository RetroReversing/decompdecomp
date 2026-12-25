---
title: IDO 7.1 NCC, a float field set-up with a loaded 2.0f; `(f32) (s32)` on a byte and `x = x * k`, not `x *= k`
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
families: [ido_unit_as_ncc_unfolded_double, ncc_narrow_unsigned_to_float_signed, field_store_triple_outer_swap, float_literal_global, statement_slide, store_run_order]
---

## Case

A 104-instruction N64 function that fills eight float fields of a record from two parameters, scales four of them by a
factor chosen from a `u8` global, converts them all to other units and calls one function. Recorded under `ido-7.1`,
best 3215. The sign of the C++ front end is the one of `ido71-ncc-locked-missiles-doubled-product-and-first-argument.md`:
`arg1 * 2.0f` is `mul.s` by a 2.0 loaded with `lui $at, 0x4000; mtc1`, where the C front end writes `add.s`.

## Source change and measured result

`fast_judge.py`; the 0 is the app's own. Typed from the target as C++:

| source | ido-7.1-ncc |
|---|---|
| record members, `*=` for every update, `if (G == 2.0f)` on the `u8` global | 1740 |
| the byte converted once, `f32 preset = (s32) G;`, and two of the last four updates the other way round | 1065 |
| the four unit conversions as `p->x = p->x * 0.278f` | 205 |
| and the last as `p->e0 = 0.0174533f * p->e0` | 0 |

The same function in C under `ido-7.1` scores 3965.

- **A `u8` converted to float.** NCC converts it as an unsigned word (`mtc1; bgez; cvt.s.w`, then 2^32 from `lui $at, 0x4F80`
  added); the target has `mtc1; cvt.s.w` alone. The C front end promotes it to `int` first, so a C draft judged as C++
  grows the ladder. `(f32) (s32) G` takes it away.
- **`x *= k` and `x = x * k` are not the same to NCC.** `e0 = arg2 * 12.0f; .. e0 *= k;` was forwarded: the first store went
  and the product was reused (`mul.s` straight from `$f14 * 12`), where the target stores the field and loads it again. It
  was neither the last update's spelling alone (1360) nor the first store's: the four updates between the two had to be
  the explicit form. With `e0 = arg2; e0 *= 12.0f;` the field's address went to `$v0` instead (455; 0 with the last five explicit).
  In a run of updates try all of them in the other form together.

From m2c's untouched draft, every step by the library, under NCC:

| step | score |
|---|---|
| `ido_unit_as_ncc_unfolded_double` | does not compile -> 4750 |
| `float_literal_global` | 3085 |
| `statement_slide`, `store_run_order` | 1995, 1325 |
| `ncc_narrow_unsigned_to_float_signed` (new) | 545 |
| `store_run_order` | 60 |
| `field_store_triple_outer_swap` (new) | 0 |

m2c already writes `x = x * k`, so the draft never meets the second point.

## Failed experiments

- Without the `(s32)` rule the chain stops at 990.
- For the forwarded field: an inline member function for the conversions, an inline helper on a reference, a pointer local
  to the field, and the field read through an integer address: 1065 or 1360, no better than before.
- `arg2 *= 0.5f; p->x = arg2;` for `p->x = arg2 * 0.5f;`: 1740.

## Evidence level

One function. The conversion ladder is the same source with and without the cast; why the explicit updates stop the
forwarding is not read from the compiler.
