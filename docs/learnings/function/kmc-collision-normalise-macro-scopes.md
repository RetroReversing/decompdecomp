---
title: A collision resolver: the scope of each float in a normalise macro, and constant index tables
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A 695-instruction N64 car collision function: several vectors normalised in a row with a test for a zero length,
corner pairs from two small index tables, and a volume clamped to a range.

The source change, and the measured result before and after (scores, the judge used):

Exact with: the normalise macro's length a block local of the macro and its reciprocal one function-level `f32`; the
tables as `const s32 starts[4]` locals subscripted directly in the call's arguments; and the clamp as nested
conditional macros, `CLAMPED(x)` being `((x) < 5.0f ? (x) : 5.0f)` and the volume
`(CLAMPED(x) < 1.0f ? 1.0f : CLAMPED(x))`. Together 1395 -> 0 from the version with inline functions (fast_judge).

Failed experiments that would otherwise be repeated:

With the rest exact: length and reciprocal both function-level 130; normalise as a `static inline` function 270; the
reciprocal a block local too 460.

What is controlled evidence and what is one function:

One function. The scope results were each measured alone against the exact source.
