---
title: IDO -O2, a branch over a remainder loop that never runs is a literal bound held in a local; two fixed buffers are pointer locals
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function looked like: a 112-instruction frameless N64 leaf that paints a 16-pixel border in two 320-wide frame
buffers at fixed addresses, three `for`/`for` nests with one colour. The saved best (6255 under `ido-7.1`) and m2c's draft
were goto loops with eight stores a pass, the second pointer never stepped: that buffer's address has a zero low half,
splat named it as a symbol, and m2c lost the symbol's low half in the offsets.

The source change, and the measured result (the app's judge, `fast_judge.py`, all under `ido-5.3`):

- Plain `for` nests, `((u16 *) 0x800D....)[i * 320 + j] = c;`, `u8` parameters: 5335. An `extern s16 X[]` for the second
  buffer in place of its literal address: 6745.
- The first nest's bound in a local, `s32 w = 320; ... j < w`: 2705. The target has `b .L; or $a0, $zero, $zero` over a
  one-element loop nothing reaches. With a literal bound IDO drops the remainder loop of its unrolling and steps the
  row's product as a second counter; a local becomes the constant only after that. The bound is a local in that nest only.
- `j + i * 320` for `i * 320 + j`: 2700, registers only.
- Both buffer addresses in pointer locals, `u16 *fb0 = (u16 *) 0x800D....;`: 0. One of the two alone: 115 or 2700.

`andi $t7, $a1, 0xFF; andi $t8, $a2, 0xFF` in new registers is `ido-5.3`; `ido-7.1` masks in place (`andi $a1, $a1, 0xFF`).
Three homes (`sw $a0..$a2`) with only two masks: the first channel is a `u8` too, its mask dropped because the halfword
loses those bits (`s32` there costs 3325).

decomp-repair #5623 has the steps as rules: `m2c_unrolled_two_buffer_fill_nests_for`, `m2c_packed_byte_parameters_u8`,
`ido_literal_bound_local_dead_remainder`, `literal_buffer_addresses_as_locals` (m2c's draft 12005 -> 6380 -> 5335 -> 2700 -> 0).

Failed experiments that would otherwise be repeated: with the literal addresses, declaration order, `s16`/`u16`
elements and a chained store all give the same 2700, and a `u16` or `s32` colour is worse (3100, 3995); the bound in a
local for the third nest too (6655); rows counted by elements, `for (i = 0x1400; i < 0x11800; i += 0x140)`, as the
target's registers read (3550); one pair of counters a nest (4225 where one pair for all gives 2700).

What is controlled evidence and what is one function: the scores are controlled edits of one function. That IDO folds
the local's constant after unrolling is read from the output, a hypothesis about uopt's order of passes.
