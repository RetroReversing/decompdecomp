---
title: Transform builder with its rotation builders and matrix product inlined, a hundred m2c float scalars to 0
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-25
---

A 1069-instruction N64 function (SN GCC 2.8.1) that turns three angles into a transform. Its saved best stood at 74573 after
58 attempts: m2c wrote about 120 `f32 spXX` and `temp_fsN` scalars, every one a compiler spill, and cut six frame matrices
into arrays of the wrong sizes. The target is a small function whose helpers were inlined: the rotation builders for X, Y and
Z once each and the 4x4 product five times. All four are also matched stand-alone functions beside it in memory.

How to see it: a pair of calls (sine, cosine) on one saved double followed by sixteen stores to one frame address, three times;
then long runs of `mul.s` with a spill slot for nearly every product, ending in sums stored to a frame matrix.

Written as `static inline` helpers on `f32 (*)[4]` parameters and one `Mtx44` local a frame matrix (standalone app judge):

| source | -mfp64 (the project's default) | -mfp32 |
| --- | --- | --- |
| rotation helpers storing row by row | 73830 | 3271 |
| their stores grouped by value: cosine, sine, minus sine, ones, zeros | | 1365 |
| those groups in the target's own order | 70281 | 0 |

The sign that the profile is `-mfp32`: the target saves and uses only even float registers (`$f20`, `$f22` .. `$f30`). Under
`-mfp64` the right C scores almost as badly as the wrong one, so judge the first typed source under both.

What else was measured under `-mfp32`:

- The product written on flat `f32 *` parameters (`a[4] * b[1]`), as its matched stand-alone C has it, is 30514. The same subscripts
  as a record's member (`((Mtx44 *) a)->m[0][4]`) are 0. The casts `(*(f32 (*)[16]) a)[4]` and `((f32 (*)[4]) a)[1][0]` inside
  the helper stay at 30514. That GCC marks only the member form as a record access is a hypothesis, not read in its source.
- The four siblings' matched C pasted in as inline helpers is 41542. Their zero locals back to `0.0f` give 37304, their
  `do { } while (0)` fences opened 31054, the product's record members 540. What is left is the place of the zero stores.
  A sibling's exact C can carry scaffolding that only its stand-alone compile needs.
- `a = b = 0.0f;` chains and separate stores in the same order give the same code.

decomp-repair: rule `inline_helper_float_array_record_member` (#5655) does the record member step. Recognising the inlined
siblings in the target and writing the calls back is repair request 1798165701-98c9.

One function; the profile and helper comparisons are controlled, each changing one thing.
