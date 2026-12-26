---
title: a heading's direction ladder as an else-if chain, and a list average divided in its accumulator
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Two N64 functions with register rows only, each closed by writing the plain form instead of tuning the saved best.

**103 instructions, a heading turned into one of eight direction bits (45 -> 0).** The best set each constant ahead of its
test, `r = 0x20; if (!(v0 | v1)) { r = 0x10; if (!(a >= K)) { ... } }`, which reads like the branch slots but keeps `r`
live across every test, so the first test's flag and `r` trade `$v0` and `$v1`. `if (a >= K0 || a < K1) { r = ..; } else if
(a >= K2) { ... }` with one store after it is exact, and so is a `static inline` that returns the bit.

| source | score |
| --- | --- |
| nest of preset constants, two flags ored | 45 |
| the same nest with `\|\|` in place of the flags | 1215 |
| else-if chain on an `s32` or `u8` local, flags or `\|\|` | 0 |
| the chain on an `s8` local | 150 |
| each arm storing the global itself | 800 |
| nested conditional expression | 1065 |

The matched function just before it in the file was the same ladder with `return`s: compile the neighbour's shape first.

**47 instructions, the average of a list of halfwords (50 -> 0).** `a[i] = (f32) ((f64) sum / K) / (f32) n;` gives each
quotient a temporary that takes `$f0` and pushes `sum` to `$f4`. The target keeps everything after the loop in `sum`'s `$f2`:
`sum /= K; sum /= n; a[i] = sum;`. Only the first in place is 10; both in one statement and then the store is 50.

decomp-repair #6424 `float_default_nest_mixed_leaf_else_chain`, #6433 `float_average_divided_in_accumulator`.
