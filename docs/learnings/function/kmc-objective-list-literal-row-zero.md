---
title: An objective list whose first row is written with the literal 0, and a halfword row step (KMC GCC 2.7.2 -O2)
kind: function
compiler: KMC GCC 2.7.2 -O2 -G0 -mips3 -mgp32 -mfp32
evidence: verified
date: 2026-12-26
---

**What the function looked like.** 242 instructions: a text list with three switches on a state, a row counter in a
halfword and a row height of 12 or 16. m2c's draft scored 11500 and carried `0 * step` for the first row. Matched to 0
with the function's own compiler and flags; the isolated judge and the app agree.

**The source changes** (each score is the finished source with that one edit undone):

- The row height is `s16`, not `s32`: 2143. In `(s16) (y + row * step)` a halfword factor lets GCC narrow the product, so
  the counter is multiplied without its `sll`/`sra` sign extension.
- The two range tests are `switch` statements with a fall-through default, not nested ifs: 3200.
- Each switch arm has its own call; the compiler joins the tails: 2120. With one call after the switch the arguments are
  loaded in another order.
- `-x / 2` on an `s8` parameter without m2c's `(s8)` cast: 660. The cast adds a second sign extension.
- `row * step` written in the call, with `row += 1` after it: 798. As a local computed before the step, the product takes
  a saved register.
- The first row uses the counter (`row * step`), not the constant GCC folded, and steps it with `+= 1` after the call:
  515 for both, 405 and 115 alone.

**What failed.** Declaring the callees' prototypes changed nothing. Widening the counter to `s32` early improves the
score and then stalls at 936; keep it a halfword until the products are right.

**Evidence.** One function, each edit controlled by undoing it. With four new decomp-repair rules
(`constant_word_factor_halfword_sum`, `m2c_zero_product_counter_step`, `negated_byte_parameter_quotient_uncast`,
`product_before_counter_step_into_call`) the library goes from the untouched draft to 0 in twelve improving steps.
