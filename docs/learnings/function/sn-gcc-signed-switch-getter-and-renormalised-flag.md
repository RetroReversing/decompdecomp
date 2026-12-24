---
title: SN GCC 2.8.1 text drawer: signed switch getter, renormalised flag, staged member argument
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281)
evidence: verified
date: 2026-12-24
---

A state-driven text drawer (223 instructions, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`): a
`switch` on a signed state field, five format-and-print blocks and a plural suffix chosen before each.

The source changes, from a typed rewrite (4410 on the app's judge):

- The suffix selects: read the count into a local first, then `if (n >= 2) s = plural; else s = space;` (not
  `s = space; if (...) s = plural;`, and not a ternary inside the call): 4410 -> 1985 -> 130. The library's
  `default_into_then` reaches 140 from the 1985 source.
- `switch (p->state)` compared the copy `$a0` only when the subject went through an inline getter returning a
  signed type (the `unsigned int` getter turns the compare tree unsigned). Rule `switch_operand_inline_getter_signed`.
- `flag = 0; if (a) flag = x != 1;` gives `sltu $v1, $v1, $v0`; the target's `sltu $v1, $zero, $v0` needs the
  comparison normalised again (`flag = flag != 0;`, as a BOOL helper would). Rule `bool_compare_renormalised`.
- `lui $v0, %hi(index)` ahead of `lui $a1, %hi(format)`: the record member passed as the argument was staged in a
  local. Rule `call_array_member_argument_block_local`.

Tried without effect: `(s32)`, `*&` and statement-expression spellings of the switch subject; `flag = a && x != 1;`
and `!(x == 1)` for the flag.

Controlled: each rewrite's effect was judged alone on one function. The explanation of why cse substitutes the
register for zero is a hypothesis.
