---
title: IDO 5.3, one pointer load for two byte stores in a row names the 5.3 back end; an unfolded 2.0 product was the integer 2, and a one-case switch keeps a hit code in its slot
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 366-instruction N64 function that turns an
actor's matrix ahead of it, tests the ground and a sight line at one or two points and sets a byte for each hit. Four
4x4 matrices in a 0x178 frame, two arms with the same tests. The target multiplies by a loaded 2.0
(`lui $at, 0x4000; mtc1; mul.s`), which looked like C++ (NCC), and its profile was `ido-7.1`.

The source change, and the measured result before and after (the standalone judge, then the app's for the exact line):

| source | ido-7.1 | ido-5.3 | ido-7.1-ncc | ido-5.3-ncc |
|---|---|---|---|---|
| C, `x * 2`, one-case switches (the match) | 385 | 0 | - | - |
| the same with `if (hit == 0) { .. }` for the two switches | - | 1295 | - | - |
| C++, `x * 2.0f`, plain ifs, no local for the second ground height | - | - | 385 | 0 |

What each part of the target said:

- **The back end.** `lw $t1, 0x178($sp); sb $zero, 0x5F8($t1); sb $zero, 0x5F9($t1)`: one load of the spilled pointer for
  two stores. Every source tried under IDO 7.1, C or C++, loads it again before the second store (385 for
  either source that is exact under 5.3). A matched function of the game with the same shape is `ido-5.3` too (its
  source scores 495 under 7.1). With that pair in the target, judge 5.3 before trying more sources under 7.1.
- **The 2.0 product.** IDO's C front end folds `x * 2.0f` to `add.s`, but keeps `x * 2` with the integer as `mul.s` by a
  loaded 2.0: 3683 -> 1633 under 5.3 and 3819 -> 1779 under 7.1 on the first typed C. So an unfolded 2.0 does not prove
  C++: both languages reach 0 here, and only the C spelling needs no compiler the app lacks.
- **The switch.** `switch (hit) { case 0: if (..) farHit = 5; else farHit = f(..); break; }` leaves a block after the
  inner join, so `farHit` is stored to its slot in each arm and read back. With `if (hit == 0)` it is coloured `$v0` in
  the first arm. The library's `nested_if_tail_label` gets the same block from two empty labels (1295 -> 190 -> 0),
  which is scaffolding; the switch is not.
- **The order.** The doubled pitch is computed before the doubled yaw (4 -> 0 in the C++ version), although yaw is used first.

From m2c's draft (13830 under `ido-5.3`): `ido_float_mul_two_int` 11402, `m2c_passed_matrix_words_as_float_arguments` (new,
decomp-repair #5804) three times 3783, `ido_equal_test_one_case_switch` (new, same pull request) 2623, then existing
families 40 (`ido_sp_declaration_order`, `m2c_saved_webs_named_by_home`, `store_before_local_sum`,
`indirect_call_arity`, `float_temp_merge`). The last 40 is by hand: register-only locals declared where the target's
frame has unnamed words, and the pitch product first.

Failed experiments that would otherwise be repeated:

- Thirteen other spellings of the `hit == 0` condition and its arms: no change from 1295.
- Under `ido-7.1-ncc` no source avoided the second pointer load.

What is controlled evidence and what is one function: the integer and float spellings, the switch and the if, and the
two compiler versions were each compared with the rest of the source unchanged. That 7.1 always loads the pointer again
rests on this function and the one matched sibling.
