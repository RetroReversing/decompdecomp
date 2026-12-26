---
title: camera path points past a slanted wall: a frame box record in its own block, chained stores, an s16 endpoint local
kind: function
compiler: KMC GCC 2.7.2 -O2 (gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2)
evidence: verified
date: 2026-12-26
---

What it looked like: 556 instructions that build a camera's path in two arrays of points. Seven neighbouring halfwords are filled in
the frame (`sh 0x30..0x3C($sp)`), some never read, one pair interpolated (`trunc.w.s`), and read back with `lh`. The saved best
(33632) was m2c's draft.

The source change (app's judge): typed from the target with the record of three matched neighbours, 1537 at the first compile, 0 at
the seventh.

- The seven halfwords are one record, a wall's box and flags, declared **in the block that fills it**: the address-taken pointer
  passed to the call before it then gets the lower home. Declared at the top 55 (stack rows only).
- The box's own flags are tested, `box.flags = w->flags; if ((box.flags & 3) == 0)`: one `lhu`. Testing `w->flags` again is 545.
- The interpolated arm holds one end in an `s16` local, computes the other and stores the local last:
  `s16 v = w->z0; box.z1 = (pos.y - w->y1) * (w->z1 - v) / (w->y0 - w->y1) + v; box.z0 = v;`. The field read in place 684, an `s32`
  local 502, the store before the computation 1582. The halfword local, once in each of two arms, also gives the target's 16 unused
  bytes above the locals: with the field read in place or an `s32` local the frame is 0x78 against 0x88.
- `T.b[T.n].x = T.a[T.n].x = v;` for every pair. Two statements 14721, the chain the other way round 2350.
- `while ((T.n != 3) & !done)` with `u8 done` (`xori; xori; sltu; and`). With `s32 done` 200, with m2c's `(s ^ 1)` on a word 1285.
- One `done = 1;` after the inner tests; reorg copies it into a branch's slot, and m2c writes it twice (70).

From m2c's draft: the globals as one record (still by hand, on the repair list) 26508, then the library alone:
`m2c_frame_seven_halfwords_box_record` 17928, `parallel_member_arrays_store_chained` 13555, `join_tail_arm_inline` 8259,
`m2c_condition_bit_shared_else_as_or` 4549, `m2c_xor_guarded_do_byte_flag_while` 3190, `independent_statement_swap` twice 1032,
`m2c_value_temporaries_readback` 383, `else_single_arm_swap` 123, `delay_slot_duplicate` 55,
`frame_record_declared_in_filling_block` 0 (decomp-repair #7381 has the five new ones).

Changed nothing: `ABS(E) > K` for m2c's `if (t < 0.0f) { if (!(-t > K)) { } else { goto L; } } else if (t > K) { L: .. }`.

One function; the figures are controlled (one aspect undone from the exact source, or from the draft's finished form). Why the
halfword local leaves the frame words was not read from a dump.
