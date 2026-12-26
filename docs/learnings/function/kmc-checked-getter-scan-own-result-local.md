---
title: A scan through a bounds-checked getter whose lookup has a result local of its own (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

An N64 function of 53 instructions, gcc-2.7.2-kmc `-G0 -mips3 -mgp32 -mfp32 -O2`. A loop compares a key with the name of
each entry of a counted table (`table != 0 && i < count ? table[i].name : 0`) and the found index, or -1, is looked up
with a call. The target saves `$s0`..`$s4` in a 0x30 frame; m2c's draft, with one local for the element, the call's
result and the return value, saves four registers and scored 964 (961 with a `volatile u64` pad).

The source change, and the measured result before and after (scores, the judge used):

`s32 r = 0;` set before the scan and returned at the end, and the scan as `while (i < n && cmp(key, get(t, i)) != 0) i++;`:
0 at the first compile (fast_judge, then the app). The getter as a `static inline`, as a nested conditional or as
`a && b ? x : 0` gives the same code, and so does the scan as an inline function (a matched neighbour is exactly
that scan). `r = 0` written after the scan instead: 397, the fifth saved register gone.

What to try next time, or what failed on the way:

The register saved and never set in the loop (`move $s3, $zero` in the entry guard's slot) is a result local
initialised at its declaration. Look for the matched neighbour that is the function's inner part first.
decomp-repair rule `goto_checked_getter_scan_lookup_while` (#6557) takes the draft to 0 in one child. A lower score (315)
that returned the last examined value was a wrong program.
