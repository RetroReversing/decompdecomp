---
title: An angle parameter offset twice is changed in place from a saved copy
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 54-instruction N64 leaf that adds two offsets in turn to a double angle, wraps it at 360 and tests it against 0..90. The
saved best was 145, m2c's draft with a local for each sum; the target saves the argument (`mov.d $f4, $f12`) and computes
both sums into `$f12`.

Source change: `x = arg0; arg0 = arg0 + A; if (arg0 >= C) arg0 -= C; ... arg0 = x + B; ...` (145 -> 25), then the four double
globals as literals (25 -> 0, the app's judge), which exchanges the saved copy's and the limit's registers. The literals
alone on the saved best are worse (160), so the parameter comes first. The negative offset must stay a sum: `x + -45.0` is 0
and `x - 45.0` 200, since the pool then holds 45.0. The function just before it, matched, had the same shape: read the neighbour first.

No help with the globals kept: any staging of the second sum (`x += B; arg0 = x;`, `arg0 = x; arg0 += B;`, 25 each).

Controlled: decomp-repair `float_parameter_two_offsets_in_place` gives 30 from the saved best, then the shipped
`explicit_loop_backedge` 25 and `double_literal_global` 0.
