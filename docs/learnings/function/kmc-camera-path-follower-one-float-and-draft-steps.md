---
title: A camera path follower, exact at the second typed compile and from m2c's draft by rules (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 282-instruction N64 routine that moves a camera along a short list of points: it sums the segments' lengths, divides by
the frames left, walks that distance along the path dropping the points it passes, and fades an object by the square
root of its distance. The saved best was m2c's untouched draft (10720). Scores are the app's judge.

**Typed rewrite.** The record came from a matched neighbour (every global here is one record, so `(D & 0x20) && D < 0x40`
is a one-line macro on its member), extended with the point array and its count from a matched callee.

- `u16 i` in a `for`, `u8 done` in a `while (!done)`, `f32 d[3]` filled a component a statement and passed as
  `f(d[0], d[1], d[2])`, `total += sqrtf(..)`: 170 at the first compile. The four remaining rows were the last square
  root in `$f20` before a call where the target has it in `$f0` and copies it in the call's delay slot.
- Its result in the path's own `total` local, not one of its own (`total = sqrtf(dist / 15000.0f);`): **0**. In the
  distance's local 1092, written inside the call's argument 1762.

**From the draft.** With three new decomp-repair rules (#7219) the library goes 10720 -> 6167 -> 3860 -> 3185 -> 2205 ->
1815 -> 1035 -> 415 -> 200 -> 30 -> 0:

- `f(x, y, M2C_BITWISE(f32, t), z)`: after two leading floats the third goes in `$a2` (`mfc1 $a2`), so the word is only
  what m2c found there and `z` is the third argument. Dropping the last argument instead gives another program
  (`m2c_word_beside_third_float_argument_dropped`).
- `if (!(0 & 0xFF)) { do { .. v = 1 & 0xFF; } while (v == 0); }` where the target has `andi $v0, $s1, 0xFF` at both
  tests: m2c put the flag's constants in place of the flag (`m2c_constant_flag_mask_reads_flag`; 2881 -> 885 alone on a
  cleaner stage).
- Components computed x, z, y and stored the same way are the scheduler's order (the third argument's `mfc1` pulls its
  load up). In a loop, statement order also numbers the hoisted member addresses, so `$s2`/`$s3` were exchanged
  (`m2c_vector_components_scheduled_z_before_y`, 30 -> 0).

On the finished C, the globals as separate externs instead of one record are 2216, but the draft does not need the record:
folding its `&G + 0x30` pointer (scaled by four under `extern M2C_UNK G`) with the existing
`m2c_scaled_symbol_step_record` is enough.
