---
title: two camera routines (810 and 1155 instructions) typed from the siblings' record and inline helpers, a sign set through a pointer with a return in each arm, and a record that starts before its first member
kind: function
compiler: KMC GCC 2.7.2 -O2 (gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2)
evidence: verified
date: 2026-12-26
---

What they looked like: a mode dispatcher and a follow routine of one camera file. A flag word at the lowest address of the globals, long
runs of `lwc1`/`swc1` on neighbouring members, a frame pair filled and passed to a turning callee, and the same three-axis step
(`eye += (to - eye) / n`, the middle axis under a test) many times. The saved bests (30467 and 35358) were m2c's drafts.

The source (app's judge, 0 for both): written from the target with the matched neighbours' record and `static inline` helpers. First
compiles 1511 and 8885. The step helper takes the divisor: called with 0 only its plain copies are left, with 1 no division,
so arms that look unrelated in the draft are the same call.

What closed the rest, each figure the finished source with that one thing undone:

Follow routine (810 instructions):
- `set_to(out[0], out[1], out[2])`, a setter naming the record, for three stores after a call: 370 written out. Inlined, all three values are
  loaded first and each store names its global (`lui $at; swc1`).
- `f32 dx, dz` set before `v[0] = dx; v[1] = dz;`: 415. A setter taking the two addresses was wrong (630).
- `a = b;` in the smaller-value arm before the call that takes it: 485 with `b` passed.
- The output buffers (`f32 out[3]; void *box;`) declared in both blocks that use them: 19 with one pair at the top. Each block's aggregate
  has its own frame slot.
- Arm order of the last test: 220.

Mode dispatcher (1155 instructions):
- `{ f32 *p = &C.eye.x; *p = nabs(*p); }`, `nabs` a `static inline` with `return` in each arm, for `x = (x < 0) ? x : -x`: 4880 with the
  conditional in place, 4920 with only the pointer, 3805 with only the function. Target: `addiu $v0, %lo(G)`, `lwc1 $fv1, 0($v0)`, `mov.s` / `neg.s`,
  `swc1 $fv1, 0($v0)`.
- The record declared from an address before its first used member: 3310 when it starts at that member. The member is then the bare
  symbol, and the target's `lui $at; sh $v0, %lo(D)($at)` came out as `sh $v0, -0x54($s1)`. Where the record really starts is not known; the
  matched pad is one that works.
- `rotate(angle, &v[0], &v[1], a, b)`, an inline helper, for two stores and the turn call: 935 written out in two arms.
- Three-float copies between members through `set_look(x, y, z)`: 525 written out.
- `list = f(); i = 0;`, not `i = 0; list = f();`: 40 (the saved registers of the two swap). The zero is in the call's delay slot in the target,
  so the wrong order looks right.

Library, one step from each of those sources: `reload_temp_inline` (485), `branch_orientation` (220), `local_array_scalars` (415 and 935) and
`fence_initialiser_run` (40, with a fence) already reach 0. Nothing improved on 370, 525 and 4880, and 3310 only went to 3010. New rules, merged
in decomp-repair #7427: `global_vector_member_set_inline` (370 and 525 to 0), `float_member_sign_set_through_pointer_inline` (4880),
`global_record_starts_before_first_member` (3310), `list_fetched_before_counter_zeroed` (40, in plain order).
On the repair list: 1798320680-e1df (the draft to the siblings' record and helpers), 1798320680-d5d0 (buffers declared in each block; the
library's best there is `frame_gap_scaffold`, 10).

The figures are controlled (one aspect undone from the exact source); the reasons given for them are read from the rows, not from RTL dumps.
