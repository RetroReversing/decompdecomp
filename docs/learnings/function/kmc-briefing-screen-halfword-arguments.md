---
title: A briefing screen of centred text, exact at the first typed compile; halfword arguments to unprototyped callees
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function looked like: a 580-instruction N64 mission briefing screen (a title drawn twice, a menu of boxes, five
centred lines of text chosen from tables of messages), its saved best m2c's untouched draft at 37954.

The source change: written once from the target with typed records, 0 at the first compile (isolated judge, then the app:
matched, 0). Every line is `f(&g, (0x72 - width(text(K))) / 2 + 0xA2, y, text(K), 0)`, whole, in each arm of the
`if`/`else`; cross-jumping joins the tails. Message, box and icon tables and prototypes come from matched neighbours.

With only one thing left as the library's typed draft had it in the finished source:

| left as it was | score |
|---|---|
| the calls after the `if`/`else`, their arguments in locals set in the arms | 6805 |
| the lost fifth argument (`0`) of the text drawer, its prototype left out too | 5900 |
| the text drawer unprototyped, its `x` a word | 2840 |
| `-1` for a byte colour, the callees unprototyped | 1500 |
| the width callee's result as `s32`, masked | 1040 |
| the message key in the rows behind a pointer member an `s32` | 800 |
| three more callees unprototyped where the target sign-extends an argument | 300, 279, 205 |

- An `sll 16; sra 16` on an argument is the callee's `s16` parameter. Under `s32 f();` a cast at the call,
  `f(&g, (s16) (n - 1), ..)`, is the same code (all four callees: 3774 -> 0).
- m2c's `s16` temporary carries that width; writing the temporary into the call without a cast loses it.
- A `u16` parameter passed on as `s16` is `lhu` from its home, then `sll; sra`.

From the untouched draft the library reaches 0 greedily, each step improving, with decomp-repair #7173's rules:
`typed_draft` 26640, `arm_tail_call_locals` 15840, `ido_outparam_array_promote` 11259, `call_argument_sra_halfword_cast`
9415, `call_negative_byte_literal_unsigned` 7915, `call_into_arms` 6985, `stack_argument_tail` 5305, `call_into_arms`
3095, `halfword_argument_local_run_in_call` 800, `record_first_word_argument_read_lhu` 0. (The first three over all
families, 700 variants judged; the rest limited to the families named here.)

The function right after it (765 instructions, the same screen for two saved games side by side, its best the draft at
41793) was 0 at the first compile from this one's C. From its draft the same families reach 765 in 14 improving steps,
then `halfword_argument_local_run_in_call` with a site for a pair of locals 0 (without that site
`halfword_local_widened_cast_assign` twice: 345, 0).

Two functions; the scores are from the isolated judge.
