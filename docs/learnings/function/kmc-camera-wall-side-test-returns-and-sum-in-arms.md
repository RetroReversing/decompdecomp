---
title: a camera's wall side test; a float sum written in both arms of an if, ABS() on both sides of a comparison, one return a guard
kind: function
compiler: KMC GCC 2.7.2 -O2 (gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2)
evidence: verified
date: 2026-12-26
---

What it looked like: a 441-instruction predicate that compares a wall record's `s16` corners (`lh; mtc1; cvt.s.w;
c.le.s`) with a camera's floats and returns 1, 2 or 3. The saved best (13153) was m2c's draft: goto arms, commas that
set the result inside the conditions, two shared tails.

The source change (app's judge): a typed rewrite from the target, 13153 -> 145 at the first compile, then 0.

- The camera as one record, the wall as a record of `s16` members and a `u16` of flags. With the same globals as separate
  `extern f32`s the finished source is 505.
- One `return K;` a guard: `if (A && B) return 1; if (C && D) return 2;`. `li $v0` in the slot of each `bc1t` to the end
  is what m2c reads as `(v = 1, ..)`.
- `if (ABS(x) < ABS(y)) return 1; return 2;` with the ternary macro. Signs: `bc1tl; neg.s` on the first value, then the
  comparison twice, once with the second value negated, each copy with its own branches. With m2c's two locals 3200.
- `if (d.x == 0.0f) { k = d.z; } else { k = d.z / d.x; }`, `d` a frame vector whose members are stored round the branch.
  `if (d.x != 0.0f) k /= d.x;` gives 1945, scalars for `d` 2363.
- The last step, 145 -> 0: `h = y + C.h` written in **both arms** of the `if`/`else` that picks `y`, not after it or in the
  next test. Written once, the test's `lui; addiu` of the other operand's address (kept in `$s0` for later) comes before
  the `add.s`, and `$f0`/`$f2` are exchanged. The arms' equal tails are merged by cross-jumping, after the first scheduler.

Failed on the 145: an `f32` local set after the join (525), a reused local (515 to 945), `C.h + y` (125), `f32 y` (490),
the subtraction in two steps (310), the comparison moved over (585); a local for either operand or the other `<`/`>`
spelling changes nothing (145).

From m2c's draft decomp-repair reaches 0 alone: `m2c_absolute_differences_compared_goto_ternaries` (its float sites),
`goto_draft_restructured` 7413, `comma_constant_guards_split_returns` 5018, `joined_value_float_sum_into_arms` 4968,
`unread_store_frame_vectors` 3905, `callee_return_wide` 2125, `join_tail_carried_values` 1410,
`neighbour_globals_as_record` 905, `guarded_divide_in_place_own_quotient` 0 (decomp-repair #7240).

One function. That the arms' tails merge only after the first scheduler is read from GCC's pass order, not from a dump.
