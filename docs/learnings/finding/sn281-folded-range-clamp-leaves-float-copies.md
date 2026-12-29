---
title: A range clamp folded on a known zero leaves float copies between tracked records (SN 2.8.1)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:
Two N64 functions (78 and 79 instructions) that zero several debug records `{ f32 cur, min, max; }` and update each
record's least and greatest. Registers and three to four missing `mov.s`: the target keeps the first record's value in
`$f4` (`mov.s $f4, $f2` in the delay slot of the first `bc1f`), stores `$f4` to each later record and compares a copy
(`mov.s $f2, $f4`); ours stores and compares one register. SN GCC 2.8.1 -G0 -mips3 -O2 -mfp32.

The source change, and the measured result before and after (scores, the judge used):
Exact judge. Every record goes through the macro its other uses show (a matched sibling had it): set, clamp to a literal
range, track.
`g.cur = 0.0f; if (g.cur < -100000000.0f) g.cur = -100000000.0f; if (100000000.0f < g.cur) g.cur = 100000000.0f;
if (g.cur < g.min) g.min = g.cur; if (g.max < g.cur) g.max = g.cur;`
415 -> 0 and 340 -> 0 (3500 without the clamps). GCC folds the clamps where it knows the value is zero, so no compare is
left, but cse had already ended its path or dropped an equivalence there. `-fno-cse-skip-blocks` on C without the clamps gave
the copies too (220), which is what pointed at cse. The one clamp that is not folded shows the upper limit's `lwc1` at the
top of the function. decomp-repair rule `zeroed_tracked_stat_folded_range_clamp` (RetroReversing/decomp-repair#8324).

Failed experiments that would otherwise be repeated:
About 4,000 spellings of the value, copies, inline helpers and `do { } while (0)` without the clamps. The limits read by
address (`*(f32 *)0x13B9B4`) are never folded (6555): they must be float literals. Clamps as `else if` 2990-3500, the
record passed by pointer to an inline helper 390-1220.

What is controlled evidence and what is one function:
Two functions of one game; the path-ending mechanism is inferred from the flag experiment, not traced in a dump.
