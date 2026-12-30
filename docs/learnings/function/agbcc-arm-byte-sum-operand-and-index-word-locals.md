---
title: agbcc_arm: a byte added into a word sum, and the sum's low byte, are `int` locals, not `u8`
kind: function
compiler: agbcc_arm -O2
evidence: verified
date: 2026-12-30
---

Six GBA twin functions (an add-with-carry step of an emulated CPU) under `agbcc_arm -mthumb-interwork -O2`:
`t = arg0[K] + (arg0[0] & 1); ip = arg0[1]; s = ip + t; k = s & 0xFF; D[k] ...; (s ^ ip) & 0x80 ...; arg0[1] = k;`.
With `u8 ip` and `u8 k` every instruction form was right but registers were swapped: the target keeps `arg0[1]` in
`ip`, the sum in r1/r2 and the index in `lr` (`ldrb ip, [r0, #1]`, `and lr, r2, #0xff`); ours loaded into a scratch
register, copied it (`mov lr, r2`), and put the sum in `ip`.

The change: declare `ip` and `k` `int`-wide (`s32` or `u32`); `t` stays `u8` (it truncates), `s` may be either.
Judge scores (app's scoring, isolated judge then submitted to the app, all six exact):

- `arg0[K]`, K != 1: 1005 with both `u8`, 980 with only `k` widened, 490 with only `ip` widened, 0 with both.
- K == 1 (the addend is `arg0[1]` itself): the saved best `t = arg0[0] & 1; ip = arg0[1]; t = ip + t; s = ip + t;`
  went 600 -> 300 (`ip`) / 565 (`k`) / 5 (both). Exact as `ip = arg0[1]; t = ip + (arg0[0] & 1); s = ip + t;`
  (the addend order), and `split_read_modify_write` reaches it from the 5.

Failed, not to repeat: `t = arg0[1] + (arg0[0] & 1); ip = arg0[1];` (595); adding the carry into one `u32 s` and
then `s = ip + (u8)s` (235); `u16` sum (775-875).

The library's `narrow_widening` reaches it in two greedy steps, but `prove_chain --families all` from the 1005 form
takes another first step and stops at 150. decomp-repair rule `byte_sum_operand_and_index_locals_word` (#8404)
widens both in one child. Controlled: the rule's child on the pre-fix C scores 0 (K != 1) and 5 (K == 1).
The compiler-pass reason (the `u8` load goes through a temporary and a copy) is read from the output, not confirmed
in the source.
