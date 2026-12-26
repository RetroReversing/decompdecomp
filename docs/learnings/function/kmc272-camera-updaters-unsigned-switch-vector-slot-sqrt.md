---
title: Three typed rewrites: an unsigned switch with its shared arm written twice, a float vector inside the frame array, a store above the inlined sqrtf (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Three neighbouring functions of one game, written once from the target on typed records (one to four compiles each), then
the smallest edits from the old best measured so the library finds them. Scores are the app's judge.

- **A camera updater (122 instructions, 1005 -> 0).** `li $v0, 1; beql $v1, $v0; beqz $v1; li $v0, 3; beq $v1, $v0; j end` for a
  mode whose cases 0 and 1 do the same. `case 0: case 1:` on one arm is one range node (`sltiu 2`, 600; on an `s32` mode
  `bltz; slti`, 700). The arm written out under each label gives a node a value, and the mode must be unsigned
  (signed 670, unsigned 0); cross-jumping merges the copies. With it: an absolute value of one expression, `abs(p->a - *p->n / 2)`,
  where m2c stages the minuend. From the old best: `field_reads_through_offset_pointer` (705),
  `ne_pair_third_case_unsigned_repeated_arm_switch` (45), `staged_difference_abs` (0).
- **A camera control function (278 instructions, 763 -> 0).** Three loads then three stores of a velocity are a record
  assignment. m2c's `s32 sp20[32]; f32 sp50;` puts a float the array already covers into a slot of its own (frame 8 bytes
  too large): it is the first component of a vector at element 12, and element 14 is a float too (`lwc1; trunc.w.s`).
  From the old best: `searched_member_triple_record_copy` (426), `passed_float_slot_inside_word_array` (220),
  `fence_strip` (0). In the typed version the pad's buttons and stick are one record's members (1700 -> 1000), the rate is
  one expression `(s32)(f32)(-d.z * 2) + speed` and not a local set twice (45 -> 0), and the clamp is a call in each arm.
- **An object thrower (232 instructions, 1081 -> 0, typed version exact at the first compile).** `sqrt.s; lw; c.eq.s; addu; bc1t;
  sw` in the slot, `jal sqrtf`: the builtin's errno check, with a store written before the call. m2c writes the check out and
  puts the store between. Dropping the check alone is worse (1152); the store above the call with it is 0:
  `sqrtf_nan_fallback_store_first`. `mtc1; cvt.d.w; bgez; add.d; cvt.s.d` is `(f32)` of a callee that returns `u32`.
