---
title: GCC 2.96 on the GBA: bytes read through a stepped parameter, and an unread first parameter still in r0 at the first bl
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

A 66-instruction Thumb function stores eight bytes, read one after another through its second argument, as words in a work
record (`ldrb r3, [r1]; str r3, [r4]; adds r1, #1`, the last one `ldrb r3, [r1, #1]`), then calls a formatter and a text
drawer. Its copy at another address in the ROM is the same code.

Written from the target it was exact at the first compile, with two things m2c's draft had wrong:

- The bytes are `*arg1++` on a `u8 *` parameter, eight times. m2c writes a chain of copies (`t = arg1 + 1;` with
  `M2C_FIELD(arg1, u8 *, 1)`), and GCC then folds the last steps into the loads' offsets (`ldrb r3, [r1, #2]`), one
  `adds r1, #1` short.
- There is a first parameter that nothing reads. `r0` is never written before the first `bl`, so it is that call's
  argument: `f(arg0)`. m2c starts the list at `arg1` and calls `f()`, and the compiler takes the pointer from `r0`:
  28 register rows. When m2c's first parameter is called `arg1`, look for this first.

| C | score |
| --- | --- |
| m2c's draft | 680 |
| first parameter only | 520 |
| byte walk only | 175 |
| both | 0 |

The scores are the isolated exact judge's under the profile above; the app recorded both copies matched. The source is exact
with `-freorder-blocks` in place of `-mcpu=arm7tdmi` too, so a function with one epilogue at its end says nothing about that
flag. Reading the record's pointer from its global again at each store, or once into a local, gives the same bytes: GCC 2.96
reuses the loaded pointer across the eight stores, and loads it again only after the call.

Under GCC 2.96 a member too far for the store's offset is built as `movs r3, #0xBC; lsls r3, r3, #3; adds r4, r2, r3` when
the offset is a byte shifted, and comes from the literal pool otherwise (`0x5E4`), so a run of neighbouring words
alternates between the two. That is one array, not two kinds of access.

decomp-repair's `passthrough_param_gap` gives the parameter (680 -> 520) and the rule `m2c_byte_reads_walk_parameter` the walk: draft
to 0 in two steps. Before that rule, `prove_chain.py --families all` stopped at 520 after 400 judged children.

One function and its copy; which pass folds the steps was not checked in the compiler's source.
