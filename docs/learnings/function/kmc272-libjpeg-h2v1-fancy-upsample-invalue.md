---
title: libjpeg's h2v1_fancy_upsample is exact from the published source; invalue is one int for every sample
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

A 59-instruction N64 function: a row loop bounded by a word at `0x114` of the first argument, `* 3`, `+ 1`, `+ 2`, `>> 2` over
bytes, and an inner counter of `field - 2`. That is libjpeg's `h2v1_fancy_upsample` (jdsample.c). The published shape
(`for` over the rows, `*inptr++`, `*outptr++`, one `int invalue`) was byte-identical at the first compile, with no pad. The
saved best, a searched m2c draft, sat at 10 with an unused `int pad[2]` for the frame.

What was wrong in the saved best (10: two `addu` operand orders in the inner loop): the loop had a `u8` block local and a
`u32` for the product, where the source reuses `invalue`. Measured from it:

- `t = cur * 3` for `t = cur + cur * 2`: 20; the second sum written `t + src[0] + 2`: 40; both: 30.
- The function-level byte local as `s32`: 10. The loop's product in that same local, `a = *src * 3;`: 5.
- That and the sum order: 0.

From the exact source, a separate local for the loop's product gives 30, and the later sum's operands swapped gives 5. So the
sign is `sll $v1, $a0, 1; addu $a0, $v1, $a0`: the product written over the byte it came from. Dropping the `register`
keywords changes nothing.

It is decomp-repair rule `tripled_byte_shares_word_local` (RetroReversing/decomp-repair #8088), which takes the saved best
10 -> 0 in one child. A neighbour that also reads `0x114` of its first argument is likely another libjpeg routine: try the
published source before tuning a draft.
