---
title: A double cosine at KMC GCC -O1, with the rounding half as a conditional operand
kind: function
compiler: gcc-2.7.2-kmc
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
A 38-instruction `double` cosine (reduce by pi, round, call a sine/cosine core, negate for odd quadrants) in a game
whose default is SN64 GCC 2.8.1 `-mfp64`. Exact under `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O1`. The app's probes had
tried KMC only at `-O2` (410 with the m2c draft), and only the own compiler's other levels.

The source change, and the measured result before and after (scores, the judge used):
`q = x / PI; n = (s32) (q + (x >= 0.0 ? 0.5 : -0.5));` with double literals: 0 at the first compile (app judge).
From m2c's draft (braces stripped) under the same profile: 835; `v = -0.5; if (..) v = 0.5;` folded into the operand
where it is read (rule `default_override_operand_ternary`) 510; with the pool globals as literals as well, 0.

Failed experiments that would otherwise be repeated:
At `-O2` the same source is 885 (the scheduler orders the prologue and the division differently); `-fno-schedule-insns`
500, `-mcpu=r4600` 740. The literals alone on the draft are worse (1210). `if`/`else` into the result local then
`q + r` is 10 at `-O1` (the odd-quadrant test reuses `$s0` instead of `$v0`).

What is controlled evidence and what is one function:
One function; isolated-judge scores, the final source confirmed by the app.

The sine beside it (56 instructions, same profile) is exact with the same reduction, `if (r < 1e-8 && r > -1e-8) {
return r; }` and a second local for the core's result. Its m2c draft reads the picked half as the sum's right operand
(`x / PI + v`): 830, the pick folded into the operand 510 (decomp-repair #5329, #5330: the same rule), the literals as
well 0, so the draft's guard flags and shared result need no change. Folding it as a statement (`v = c ? a : b;`,
`guarded_constant_ternary`) is 545. The two `1e-8` bounds may stay pool externs: `double_literal_global` writes no
literal that needs an exponent.
