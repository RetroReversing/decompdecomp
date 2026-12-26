---
title: KMC GCC script queries (angle test, distance) with calls nested in arguments, squares in place and u32 conversions
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

Three functions of an N64 game's script engine, each a `switch` on a script argument that looks up one or two actors.
Scores are the app's judge.

- The angle tests (225 and 206 instructions; 2185 -> 0, 8711 -> 0). The lookups are one nested expression,
  `p = f(g(h(..), k(arg, 2)));`. The result is not `return (r & 0xFF) ? 0 : 1;`, which GCC folds to `sltiu` where the target
  branches (`beqz; li 1; j; move 0`). It is a positive guard round the work, `if (!test(..)) { return 1; }` in each arm and
  one `return 0;` after it. From the 2185 best, turning the guard round (1960) or splitting the return (2245) alone does not
  help; together they give 1385. decomp-repair `masked_guard_ternary_return_per_call` does both and the existing families
  then reach 0. m2c's `v = 1; if (c) { return 0; } return v;` is the same thing: `preset_one_result_returned_by_test`.
- The distance query (298 instructions, 4080 -> 0). `2147483648.0` and `4294967296.0` as `ldc1` constants are GCC's own
  conversions: `return (u32) sqrt(..)` in an `s16` function, and a `u32` field passed to `sqrt`
  (`double_to_u32_extern_bound_collapse`). Squares kept in the register of the difference (`mult $a0, $a0; mflo $a0`) are
  statements of their own, `dx = dx * dx;`: inline squares 585, in place 0 (`integer_squares_kept_in_own_locals`). The two-term
  distance must hold its second difference in `dz`, the last local of the three-term one: 120 -> 0
  (`two_term_square_sum_third_local`). Locals declared inside each case are worse (585 to 1405).
