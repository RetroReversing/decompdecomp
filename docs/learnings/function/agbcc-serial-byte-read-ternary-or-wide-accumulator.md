---
title: agbcc serial byte read, the OR through a ternary or a wide accumulator
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-25
---

A 30-instruction GBA routine clocks in eight bits: a mask starts at 0x80 and shifts down, a `u8` result gets the mask
ORed in when a pin read is nonzero, and the result is returned. The target's `beq` over the `orrs` lands on the
`lsls; lsrs` that narrow the result, and a copy `adds r5, r4, #0` follows. In m2c's draft (`u8 var_r5; u8 temp_r4;`,
`if (f() != 0) { var_r5 |= var_r6; } temp_r4 = var_r5; var_r5 = temp_r4;`) the skip jumps past the narrowing, and every
register is one off.

The source change, and the measured result (isolated judge; the ternary with one `u8` local confirmed by the app):

- Draft: 50.
- `r |= f() ? m : 0;` with one `u8` result: 0. It is also exact on the draft with its copies kept.
- The draft with the accumulator declared `u32` and the `u8` copy kept: 0. This is the library's `narrow_widening`,
  which `prove_chain.py --families all` finds in one step.

Failed experiments that would otherwise be repeated:

- `if (f() != 0) r |= m;` with one `u8` result: 180; the same with `else r = r;`: 180.
- A `u32` result narrowed in place, `r = (u8) r;`: 170; never narrowed in the loop: 520.
- `r = f() ? r | m : r;`: 485.

The likely reason (hypothesis, no dump read): the skipped path must still need the narrowing, so either the accumulator
is wide or the narrowing belongs to an OR that both paths run.

One function; the scores are controlled edits of one source.
