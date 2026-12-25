---
title: IDO NCC: a u8 member converted to float as an unsigned word, and a quotient kept in the product's local
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

## Function and compiler profile

- Project `aero-fighters-assaul` (N64), `func_802F8470` (`0x802F8470`, 222 instructions): a full-screen colour fade, sibling of the matched
  `drawTimedScreenFlash` two functions on, whose C gives the prototypes, the call order and the matrix.
- Was `ido-7.1` with the same flags; matched under `ido-7.1-ncc`. `ido-5.3-ncc` gave the same scores on the five sources judged under both.
- Sign of C++: four `u8` members converted to float with `mtc1; bgez; cvt.s.w` and 2^32 added (`lui $at, 0x4F80`). NCC does that for a plain
  `f *= p->alpha;`. IDO's C front end needs `(u32) p->alpha` for it, and then loses the operand order of the one `mul.s`.

## Source change and measured results

All with `fast_judge.py`; the last one confirmed 0 in the app through `suggest`.

1. Typed records from the target, the ratio in its own local, `ratio = elapsed / duration; level = fadeIn ? .. : ..; alpha = level * p->alpha;`: 35
   (seven register rows: the quotient is in `$fa0`, the target has it in `$fv0`, the product's register).
2. The quotient in the product's local, `alpha = elapsed / p->duration; if (p->fadeIn) level = 1.0f - alpha; else level = alpha; alpha = level * p->alpha;`,
   with one `level` for both arms of the outer `if`: 14, only stack rows (the frame 8 bytes short).
3. A local for each arm (`ratio` in the first, `level` in the second), or `level` declared in each arm's block: 0.
4. The same source in C with `(u32)` casts, `ido-7.1` and `ido-5.3`: 5 (`mul.s $f0, $f10, $f2` for `$f0, $f2, $f10`).

The alpha passed to four calls is `(u32) alpha` written in each; IDO -O2 converts once and keeps the word in its own slot.

## Failed experiments

- The quotient written twice (`1.0f - elapsed / d` and `elapsed / d` in the arms): 614, or 600 with the arms as a ternary into one local.
- A named `hold` float for the byte added to the duration, to fill the frame: 155.
- In C, the clamp as a nested ternary: 4399 to 5434, where the `if`/`else if` form of the same sources gave 19 to 1705.

## From m2c's draft

11996 -> 0 by library steps alone (decomp-repair #5841: `m2c_member_load_after_double_call`, `m2c_quotient_in_product_local`,
`m2c_float_slot_values_one_local`, and two widened rules). A chain step can look useless alone: writing the four byte conversions in place one at
a time went 309 -> 416 for the first, and 309 -> 49 for all four together.

## Scope of evidence

One function. That IDO's C front end orders the converted operand first is what the judged sources show, not read from its code.
