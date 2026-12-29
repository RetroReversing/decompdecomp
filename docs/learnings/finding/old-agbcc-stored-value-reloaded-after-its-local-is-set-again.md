---
title: On old_agbcc a stored member is read back when the local it came from has been given another value since (2740 -> 0)
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: controlled
date: 2026-12-29
---

The rule: after `p->m = v;`, cse replaces a later read of `p->m` with `v`'s register, across the ifs that follow, for as
long as `v` still holds that value. When the source gives `v` its next value in between, the equivalence ends and the
target has `ldr r2, [r0, #4]` right after the clamps, with no call or store that could have changed the member. So an
unexplained reload in the listing says: one scratch local held the stored value and then the next one (both sit in
the same register, `r1` here).

The evidence: a 592-instruction sound setup of a GBA game, `old_agbcc -mthumb-interwork -O2`. The exact C sets
`buf` to an address, stores it, then sets `buf` to a count that it clamps. With a second local for the count: 2740. The kept
address takes `r4`, a size moves to a high register, and the constant 1 shared by two stores is loaded twice instead of
living in `r9`: all register and constant rows, none of which names the cause.

Two smaller shapes of the same function, now rules in decomp-repair (#7915), each the exact C with that shape undone:

- `lsls r0, r3, #16; negs r0, r0; lsrs r0, r0, #16` is `low = (u16)x; v = (u16)-low;`. m2c's
  `(u32)(0 - (x << 0x10)) >> 0x10` compiles to the same three instructions but uses `v` for each step, which raises its
  allocation priority: 2415.
- `__floatsisf` on the `s16` value, `cmp #0; bge`, `__addsf3` with `0x47800000` (65536.0f) is `(f32)(u16)x` (rule
  `thumb_soft_float_unsigned_conversion_steps`). In `16777216.0f / x` a `u16` operand is promoted to `int` first and the
  test is gone, so the cast to float has to be written.

A loop whose counter is set after its hoisted constants (`movs r0, #7` last, `subs; cmp; bge`) is `for (i = 0; i < 8; i++)`
that the compiler reversed, not a countdown.

What does not work: naming the shared constant (`one = 1;`), a ternary or an `else if` for the clamps, `buf += ...` with
a separate count. None brings the reload back.
