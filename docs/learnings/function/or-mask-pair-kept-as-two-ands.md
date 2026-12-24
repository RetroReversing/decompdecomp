---
title: two OR-joined masks of one word are kept as two ands by a fenced first read (SN GCC 2.8.1)
kind: function
compiler: SN GCC 2.8.1 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-24
---

A 12-instruction N64 leaf takes a double in two 32-bit float registers and returns it with the high word rebuilt as
`(hi & 0x7F000000) | (hi & 0x00FFFFFF)`: two constants, two `and`s and an `or`.

The profile needs `-mfp32` (the target reads the halves with two `mfc1`; the game's default `-mfp64` cannot).

Source that matches, with `u` a union of a double and `{ unsigned int hi, lo; }`:

    do { kept = u.w.hi & 0x7f000000; } while (0);
    u.w.hi &= 0x00ffffff;
    u.w.hi |= kept;

Measured with the app's judge. Written in one expression, through two locals, or through mask variables, GCC folds
both into `and 0x7fffffff` (510). Without the `do { } while (0)` the three statements above score 120; the fence
around the second statement instead scores 30. Also tried: a `volatile` mask (1425), bit-field copies (510 to 1050),
`unsigned long long` (1500).

The fence is controlled evidence from one function. The rule is decomp-repair `or_mask_pair_fenced_split`
(PR #5462), checked from the one-expression and two-local shapes: both children score 0.
