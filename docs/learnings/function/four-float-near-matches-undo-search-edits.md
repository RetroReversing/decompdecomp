---
title: Float near-matches solved by undoing earlier search edits: flags, dead counters, helper conversions, wrap loops
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

Four functions at 40 to 391 whose best source carried edits of earlier searches. Each is 0 in the exact judge and matched in the app.

- 192 instructions, 40 -> 0. The function's own profile had `-ffast-math -fno-expensive-optimizations
  -fno-strength-reduce`, found by a flag search on wrong C. Typed C is 0 under the plain flags: one counter shared by the
  scan and the later countdown, a guarded `do` loop that steps the pointer before the counter, and an `else` in place of
  an early return. Read the "judged with" line first; flags no neighbour has are a suspect.
- 457 instructions, 391 -> 0. Raw pool reads as literals gave 30. Dropping the `dead_count` counters (90), inlining the
  literal-holding float locals (2715) and reading two `u8` symbols at `index * 0x1888` as one record array (90) are each
  worse alone; two together give 30 or 60, all three 0. The rows were an `$s6`/`$s7` exchange decided by one instruction in
  the loop's length.
- 131 instructions, 45 -> 0. Unsigned conversions (`trunc.w.s`, `cvt.d.w`, 4294967296.0) written by hand in inline helpers
  are plain `u32`/`f32` conversions. With literals 5; the helpers alone 505, literal locals inlined alone 475, together 0.
  That form is 0 with and without `-ffast-math`; only the spelling submitted, a `MIN` macro, needs the flag.
- 399 instructions, 85 -> 0. Guarded `do` loops that wrap an angle, sharing constant locals, are
  `while (a < 0.0f) a += 360.0f; while (a > 360.0f) a -= 360.0f;` (20), and a `fabsf` scale chain belongs in a local of its own (0).

Failed: undoing one search edit at a time, which mostly raises the score and looks like a dead end.

Library rules: `wrap_guarded_do_loops_as_whiles`, `fabsf_scale_chain_own_local`,
`unsigned_float_helpers_plain_literals_inline`.
