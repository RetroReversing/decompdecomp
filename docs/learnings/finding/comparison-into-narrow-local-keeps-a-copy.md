---
title: a flag local that holds a comparison is a byte when the target copies the sltiu result
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 25-instruction N64 function that asks whether a string ends in a newline: `v = 0; if (p != 0) { v = p[strlen(p) - 1]
== K; } p = 0; return v;`. The target computes the comparison in one register and copies it to the local's (`xori $v0;
sltiu $v0, $v0, 1; move $v1, $v0`); with `s32 v` ours writes the local directly (`sltiu $v1, $v0, 1`), one instruction
short.

**The source change:** `u8 v;` for `s32 v;`, 105 -> 0 (isolated judge, then the app). `u8`, `s8`, `s16` and `u16` are all
exact, under an `s32`, `u8` or `s16` return type, so the bytes do not say which narrow type it was.

**What decides it** (hypothesis, not traced in a dump): the set of a narrow local is a `subreg` copy of the word result,
which combine leaves as a move; a word local takes the comparison itself. It is the same rule as the indexed case in
[narrow-comparison-index-keeps-its-copy](narrow-comparison-index-keeps-its-copy.md), here for a value that is returned.

**Failed, all 105 while the local is `s32` or `u32`:** `if (c) v = 1;`, `v = a && b;`, `v = c ? 1 : 0;`, `v |= c`, the
operands swapped, a `u8`/`s8`/`s32` staging local, a `(u8)` cast, an inline helper. The width of the local is the only
thing that moves it.

**Repair:** decomp-repair rule `comparison_result_local_byte` (#6391).
