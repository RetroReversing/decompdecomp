---
title: A lone store through a formed address (`lui $a2; addiu $a2; sw 0($a2)`) is a member of one record of neighbouring globals; the closing call is an inlined helper
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 499-instruction N64 camera routine driven by the analogue stick, kept at m2c's untouched draft (4312 after 18 attempts).
Written once from the target it gave 1755 at the first compile, then 0 (the app's judge, every score below too):

- a matched function of the same file is inlined twice, called with 300 and 150: `s16 steps(s16 arg0)` with its two `(f32)` of a
  `u32` and one `(u32)` of a float, which m2c drafts as two copies of a page of `ldc1`, `bgez`, `c.le.d` and `0x80000000`. As a
  `static inline` its tail is cross-jumped (`li 300.0` and `li 150.0` meet at one `bgezl`);
- the default in an `else` arm, `if (f() == 1) { s = 1.0f; } else { s = -1.0f; }`: its `lui $at; mtc1` comes after the call (270 with
  the default set first);
- one float local for the first angle and the second one's product (110 with a local stepped in place), and one for the divisor and the
  later step of 2.0 (20 with its own local);
- all neighbouring globals the members of ONE record, and the last statement, `yaw = f(atan(..) * 180.0f / PI + 270.0);`, a
  `static inline` helper of the file.

The sign of the record: `lui $a2, %hi(G); addiu $a2; sw $v0, 0($a2)` for one plain store, and `lwc1 0($v0)`, `swc1 0($v0)`
for `X -= Y` on the lowest global, where a scalar global gives `lui $at` and `%lo(G)($at)`; the globals 4 and 8 bytes above still use
`$at`. Scalars 1415; the x, y, z members alone are worse than scalars; x, y, z and the two members 0x54 and 0x84 above 626; all twelve 1126.
With the record alone the lowest member's address stays in `$s0` from the `X += Y` to the last statement, across five calls, where the
target names it afresh. The last statement in an inline helper ends that: 0 from 626 and from 1126. The helper without the record
changes nothing (1415).

What did not work, from the form with scalars and `X` stepped through a pointer local (405): the store through a pointer set before or after the
call, a record of the time word and the index 6 bytes above it, a one-member record, an array: all 405. The address used
twice gave 591 (`$s0`). A volatile cast on the store gave 30, with `$v1` for the target's `$a2`: it is not the source, and the plain
record is exact. The subtractions or additions as inline helpers 505 to 2020; the tail in `do { } while (0)` 1206.

Library: `float_local_merge` finds the shared divisor (20 -> 0), `else_arm_web` the `else` arm (270 -> 0), `float_steps_own_locals` then
`float_local_merge` the angle (110 -> 90 -> 0), rule `record_tail_call_store_inline_helper` (decomp-repair #7148) the helper (1126 -> 0, 626 -> 0).
The record of all neighbours is not in the library yet: `neighbour_globals_record` joins only x, y and z (on the repair list as an
extension of `adjacent_globals_record`).

From m2c's draft (4312) every step but that record is in the library: `pure_ladder_one_condition`, `else_single_arm_swap` twice,
`unknown_extern_float_load`, `conjunct_relational_mirror`, `guarded_constant_ternary` 1997; rule `sqrt_call_sink_to_use` 1050 (its new site puts
the root's operand below the call the target makes first, decomp-repair #7165); the record by hand 1116, the helper 290; `cast_reads_narrow` 30,
`mips_float_local_reuse` 10, rule `rounded_factor_into_dead_saved_float_local` (#7174) 0. A greedy chain over all families took
`float_reciprocal_held_after_call` at 1997 and the volatile cast after it, and stalled at 1360.

Hypothesis, not read in the compiler's source: cse follows the `if`s that jump over one block from the additions to the last
statement and reuses the address, and the inlined copy's own registers stop it.
