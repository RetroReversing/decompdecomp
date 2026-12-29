---
title: Eighteen stalled near-misses: records, pre-decrement count-downs, round-up remainders, one shared exit
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

A round over one N64 game's functions with a saved score of 200 or less, all of them stalled after several agents. Every one
matched, without a profile change, a pad or `volatile`. What each one was (instructions, before -> after):

- Pre-decrement count-downs, four functions (25, 40 -> 0; 58, 35 -> 0; 115 -> 0; 130 -> 0): m2c's guarded do-while with
  `n - 1` before it is `while (--n != -1)` on a word, `while (--n != 0xFF)` on a u8, `while (--n != 0xFFFF)` on a u16.
  `n-- != 0` and `n-- > 0` give other code. It also gives the 8-byte leaf frame a search had faked with an unread array.
- Rounding a u16 size up (99, 115 -> 0): `if (w % 16) { w += 16 - w % 16; }`, not a saved mask with an add and a subtract.
  Seven other spellings of the same step scored 200 to 740.
- A search loop that returns its counter (89, 45 -> 0): `break` and one `return i` (30), then the pointer parameter stepped itself
  instead of a copy (0).
- A divisor that is an address-taken local (92, 45 -> 0): one local reread from it, used as the divisor and later as a call's third
  argument, so it is allocated to `$a2`.
- An allocation size (60, 115 -> 0): a callee's size parameter is s32, not u8 (10), then `(s32) &((u8 *) size)[n + 0x10]` for the
  operand order of `n * 4 + (n + 0x10)`. Ten other groupings stayed at 10 or went to 265.
- A task builder (121, 172 -> 0): the task array as the SDK's scheduler-task record (14, frame rows only), then two members of the
  global microcode table read by byte offset, which leaves the unread frame slot.
- Records instead of byte casts, as the whole fix: a record array read through a global by subscript at each use (150 -> 0), a
  particle step with `+=` per axis and a clamp whose last arm is `a += da` (72, 170 -> 0; the saved best had the clamp's test
  inverted), and s16 parameters with a member pointer set in the `for` body (140 -> 0).
- A stepped position kept in its own local rather than in the parameter, and a cursor written as a cast then `+= 8` (90 -> 0).
- The library alone closed two: `dead_local_stage` then `reused_temp_own_local` (25 -> 15 -> 0), and
  `const_pointer_parameter_one` (68, 120 -> 0), after more than a hundred hand spellings of its locals had stayed at 120 or got worse.

The lesson for the order of work: run `prove_chain.py --families all` on the saved best first. Two of these had no new idea in
them. The remaining three are in the findings `kmc-parameters-seen-only-in-the-schedule` and
`kmc-second-slot-load-in-jal-slot-is-a-call-result-test`.

decomp-repair rules from this round: `biased_countdown_predec_while` (guarded forms), `guarded_countdown_predec_swapped_cursors`
and `halfword_mask_round_up_remainder_step`.
