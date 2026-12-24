---
title: kmc arc setup bitfield and count local
kind: function
compiler: KMC GCC 2.7.2 -O2 -g
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
A 356-instruction N64 arc set-up (matrix set-up, then float geometry), KMC GCC 2.7.2
`-G0 -mips3 -mgp32 -mfp32 -O2 -g` (its own profile said no `-g`, where the saved best scored 3500).

The source change, and the measured result before and after (scores, the app's judge):
- `do {} while (0)`, row pointers and a late `m[3][1]` store were scaffolding; a statement-order search over the
  matrix block, with `p[0]`/`p[2]` loads assigned inline at their first use, reached 285 (from 1270 plain).
- A count converted to float for two products (`sh`, `lhu`, one `cvt.s.w` into a scratch `$f6`) is an `int` local
  converted at both uses, not `time = (f32) (n + 1)` reused (20 -> 0 with the `volatile` field; rule
  `converted_factor_int_count_local`).
- A `u16` field stored and read back at once (`sh`; `lhu`, no `andi` forward) is a bit-field, `u32 frames : 16;`,
  not `volatile u16`: both are exact, the bit-field is what a source would say. A `u16`, `s16`, union, array or
  one-member record field all forward the value (845).

Failed experiments that would otherwise be repeated:
- A `static inline` helper for the matrix block: best 1065.
- Removing `const` from the position pointer: 2025 at best.

What is controlled evidence and what is one function: one function; the bit-field reload was checked against the
other field spellings on it.
