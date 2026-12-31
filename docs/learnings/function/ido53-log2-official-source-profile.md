---
title: IDO 5.3 -O2 -mips1 matches a published integer log loop
kind: function
compiler: ido-5.3 -O2 -mips1 -G 0
evidence: verified
date: 2026-12-31
---

What the function (or case) looked like and the exact compiler and flags:

An N64 game's ten-instruction integer log loop shifts a signed 32-bit argument right until zero, counting the shifts.
Its `sra` results use `$t6` in the pretest and `$t7` in the loop; the loop-carried value is in `$a0`. The matching
profile was IDO 5.3 `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`.

The source change, and the measured result before and after (scores, the judge used):

The public WinQuake `mathlib.c` at Quake commit `bf4ac424ce754894ac8f1dae6a3981954bc9852d` identifies the routine as
`Q_log2`. Its original loop is `while (val >>= 1) answer++;` with a zero-initialized `int answer` and an `int`
argument and return. The source uses signed right shift; the meaningful caller domain here is nonnegative values, and
negative signed right shift is implementation-defined in C. The original source and target both retain the loop's
nontermination for negative inputs under this compiler's arithmetic shift.

The saved comma-staged shift scored 30 under IDO 7.1 `-O2 -mips1` with the same remaining flags. The published loop
scored 0 under the IDO 5.3 profile above, first in the local judge and then in a fresh app compiler trial; the app
reverified and saved the exact source and profile. The complete public translation unit also emitted the identical
40 bytes without relocations. The isolated source independently matched, so the full-unit compilation was a discovery
aid, not evidence that surrounding functions or globals were needed for the match. Both `int` and the candidate's
`s32` are 32-bit signed types for this ABI.

Failed experiments that would otherwise be repeated:

- The published loop under IDO 7.1 with the same `-O2 -mips1` flags scored 225. The saved comma-staged source under
  that profile scored 30, using `$a1` for both shifts. Its IDO stage listing assigns the shift expression to an
  optimizer-colored range before scheduling; this is a measured property of that candidate, not proof of how the
  original source was compiled.
- The saved source under IDO 7.1 with only `-O2` changed to `-O1` scored 1635, with locals spilled. Declaring its two
  used nonescaping locals `register` scored 445, still with an 8-byte frame and a shared shift register. An earlier
  note reports the official loop at `-O1 -mips1` scored 1235, but does not retain its complete flags.

What is controlled evidence and what is one function:

This is one verified function. The official isolated source was measured under both IDO versions with identical
remaining flags; the 225 versus 0 comparison changes the compiler. The different 30-point candidate is not a
controlled before-and-after source rewrite. No claim is made that another game's similar loop used this source or
profile; verify its ABI, source provenance, target bytes and behavior independently.
