---
title: GCC 3.0 Thumb: a value the target computes ahead of a call, a condition or a loop is a local set there
kind: finding
compiler: GCC 3.0 (gcc-3.0-gba) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

Seven steps from GBA text-editor functions of one game, each undone alone in the matched C and judged:

- `for (i = 0; i < n - 1; i++)` with `n` dead afterwards: `n--;` before the loop. 4820 -> 0
  (`thumb_loop_bound_minus_one_stepped_down`).
- `*dst-- = 0x401;` ten times in a loop: the constant in a local set before the loop. 3090 -> 0
  (`thumb_loop_repeated_store_constant_in_local`).
- `gList.count--;` after two calls: `count = &gList.count;` before the calls, `(*count)--;` after. 5095 -> 0
  (`thumb_global_member_step_address_before_calls`).
- `move(next, end - next, -size)` under an `if`: `offset = -size;` beside `size`, so `negs` comes before the `cmp`.
  4090 -> 0 (`thumb_negated_size_argument_set_beside_size`).
- `f(.., i + 0xB)` at the end of a counted loop: a counter of its own, `icon = 0xB;` and `f(.., icon++)`. 3540 -> 0
  (`thumb_loop_counter_plus_constant_own_counter`).
- `if (A <= B || A >= B + 0x400) r = 0; else r = 1;` on symbols: the start, the end and the address in locals. 630 -> 0
  from that form, 2545 -> 0 from a flag set first (`thumb_symbol_in_range_bounds_in_locals`).
- `row = &gRows[i];`: `row = gRows; row += i;`, which adds the index into the base's register. 20 -> 0
  (`thumb_element_address_as_base_then_step`).

Two smaller ones from the same functions. A callee declared `void` whose r0 the target sets last (`movs r1, #0;
movs r0, #0; bl f`) returns a word nobody reads: 30 -> 0 (`thumb_direct_callee_returns_word`). A local reused for an
unrelated value keeps its register: one variable for a colour and then for a call's packed result, 15 -> 0.

What got these functions from drafts to within a few rows was writing them again as typed C (one record type for the
editor global, real `switch`es and `for` loops); editing the saved m2c drafts did not.
