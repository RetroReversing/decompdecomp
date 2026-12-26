---
title: KMC GCC 2.7.2 -O2: a weapon-fire function that asks a state bit through a u8 inline predicate, from m2c's draft to 0 by rules
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 290-instruction N64 weapon-fire function, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2` (the function's own profile, no change).
It asks one state bit three times, picks a sound, a spread and a shake flag in a 16-case `switch` on the weapon, plays the sound,
spawns the shot and sets its power, then may play a random voice line. The saved best was m2c's draft (6421).

Judged with the app's judge (`fast_judge`, the last source confirmed by the app's `compile_and_diff`: matched).

Written once from the target with a record for the shot, `u16` weapon parameter and `u8` flags: 650 at the first compile. Then:

- the last statement's choice the other way round, `(D != 0) ? t + 0x12C : t + 0xFA`: 430 (`beql` with the `+ 0xFA` in its slot);
- the third state test in a `u8` local, with `sound = 0;` between it and the `if (on || f())`: 0. With `sound = 0;` before the test
  its `move` takes the first branch's slot, and the 0/1 is laid out `beqz; j; li 1` in place of `bnez; li 1`.

What each part of the shape does, from m2c's draft (score alone, and of the finished source without it):

| edit | alone | without it |
|---|---|---|
| `if (G & K) return 1; return 0;` as a `static inline u8` predicate, for all three flags | 4205 | 2635 |
| `!flag & (a != K)` for `(flag ^ 1) & (a != K)` | 5531 | 1230 |
| the switch's arms in the order of the target's blocks | 5466 | 970 |
| `g((flag) ? NULL : G, ..)` for a pointer staged in both arms round another call | 6021 | 695 |
| one store of the power per arm, for m2c's shared local and `goto` into the outer `else` | 5881 | 540 |
| the flag read in place, not through m2c's masked copy | 6405 | 300 |
| one choice, `NULL` when the flag or the predicate holds and else `G`, for `p = NULL` written twice | 6511 | 125 |

The `(flag ^ 1) & (..)` row: with a written `^`, the condition is compiled as two branches; with `!` the `&` stays (`xori; sltu;
and; beqz`). Observed, not read in `fold-const.c`: a hypothesis about where it is decided.

The order of the arms whose one statement was moved into a `beql` slot (three here) does not matter: first, last or in the middle
all give 0.

Library: decomp-repair #7012 adds `m2c_byte_flags_u8_inline_predicate_result`, `m2c_null_reset_in_guard_or_ternary`,
`m2c_null_or_global_argument_staged_in_arms`, `m2c_shared_store_block_goto_value_arms` and
`comparison_flag_xor_one_conjunct_logical_not`. After the arms are reordered (5466) they give 3260, 3040, 2640, 2100 and 920, then
the older `flag_temp_inline` 430, `branch_orientation` 210 and `masked_read_local_narrow` 0. The reorder is still by hand:
`switch_arms_in_target_block_order` declines a tree with folded arms (on the repair list).

Controlled: every edit undone alone (the table), and each rule run on the draft, on the source without its edit and on the
finished source (no child). One function; the flag rule also takes a second, much larger one of the game from 145694 to 99796.
