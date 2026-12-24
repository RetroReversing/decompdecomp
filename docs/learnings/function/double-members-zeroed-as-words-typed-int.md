---
title: A double member zeroed as two words was typed int; scale deltas in place
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-24
---

A 219-instruction N64 leaf of double arithmetic on one global record. The target compares, stores and scales doubles, and
zeroes two of the members as two `sw $zero` words each; the earlier C had typed one of those members `s32` and converted
through `(f64)` and `(s32)`. It also clears a double register with `mtc1 $zero` to an even and odd pair, which only
`-mfp32` writes.

The source change, measured by the isolated judge under the profile above, from the saved best (3695), one step on the
last: the member as `f64` 2795; literals instead of `extern f64` pool words 2560; `0.0` stores to the zeroed members
2440; a `goto` into the other arm's last statement written out 1795; typed members of the record read directly instead
of `(u8 *)` casts 960; `p.y += v.y` instead of staging through locals 870; the negation written in each arm 740; the
weighted sum as one expression 670; the two deltas scaled in place (`dx *= k; dy *= k;`) 475; `x <= C` where the earlier C
had `!(C <= x)`, a wrong test at equality, 0.

Failed experiments that would otherwise be repeated: inlining the `(u8 *)&G + K` casts instead of typing the record is
worse (2440 to 4545); a `Cam *p = &G;` pointer on the exact source costs 920.

What is controlled evidence and what is one function: the scores are one function. The rules
`int_view_of_double_field`, `scaled_deltas_in_place` and `staged_weighted_sum_fold` (decomp-repair) reproduce their three
steps.
