---
title: camera corner points stored through one record and its own counter, whole statement runs in each arm
kind: function
compiler: KMC GCC 2.7.2 -O2 (gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2)
evidence: verified
date: 2026-12-26
---

What it looked like: 673 instructions that write two points into two arrays of three floats at a global index
(`lh $v1, 0($a1); sll 1; addu; sll 2; lui $at; addu $at; swc1`), the index loaded again after every store, and here and
there `lui; addiu $v1, %lo(N); addiu $v1, $v1, -0x2C0; .. swc1 $f0, 0x28C($v1)` beside `swc1 %lo(D)($at)` of the same value.
The saved best (23395) was m2c's draft.

The source change (app's judge): typed from the target with the record a matched neighbour used, 2945 at the first
compile, 0 at the second.

- The `addiu -0x2C0` off the counter's address says that counter, arrays and the scalars around them are **one record**, and
  where it starts: `T.a[T.n].x`, `T.b[T.n].x`, `T.n`. As separate externs the finished source is 19165; the record begun at
  its first member read here instead of where the target's constant points 2100; offsets cast off the base 28995 and 35610.
- The two addresses for one value are a chained store, `T.a[T.n].x = T.b[T.n].x = v;` (the last target is stored first).
- An `if (side == 1)` whose arms differ in one statement holds the whole run of statements in each arm; with the common
  statements after the `if` the counter's address changes register (with one constant misread as well: 2945).
- `if (ABS(x) < ABS(y))` with the ternary macro, and a store in each arm for each picked value: a local stored after the
  join is 4580 (chained stores) and 5115 (single ones).

From the draft: `m2c_absolute_differences_compared_goto_ternaries` (decomp-repair #7240), then the record (no family yet; on
the repair list), 23395 -> 10490, then the library alone: `join_tail_arm_inline` 8235, `arm_value_use_inline` 6010,
`join_tail_arm_inline` 2325, `join_tail_carried_values` 640, `else_single_arm_swap` 320 and 0.

One function; the externs, record start and join figures are controlled (one aspect undone from the exact source).
