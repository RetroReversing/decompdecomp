---
title: "A 1035-instruction actor movement update typed from its callees: a halfword result from a word callee, a conditional step stored in each arm, a count scaled in place (KMC GCC 2.7.2)"
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What it looked like: an N64 actor's per-frame move. One flag getter called about 25 times (`andi $v0, $v0, 0xff; beqz`), an
unsigned frame count converted to float at every use (`cvt.d.w; bgez; add.d` 2^32), a frame vector stepped by a platform's
velocity, a ground height kept as a halfword, and two long arms that share the final store of the position. The saved best (9589)
was m2c's untouched draft, with a call's result lost to `unset_v0`, one vector split into `sp18[2]` and `sp20`, and `f32` for a halfword.

The source (app's judge, 0): written once from the target. All 39 callees were matched, so their C gave the actor, body and
vector records and nearly every prototype (`u8` flag getters, `u16` cell index, `s8` and `u16` arguments). First compile 1318, then 1058,
468, 15, 0. Plain C with no phantom locals; two buffers may share a frame slot through a cast, or be declared in the blocks that use them (both 0).

Each figure is the finished source with that one thing undone:

- **The ground getter is declared `s32`**, its result kept in an `s16` local that a second `s16` local copies: with `s16 f()` 595. The
  target has `addu $s3, $v0, $zero` and `addu $s0, $s3, $zero`, two saved registers; with the narrow prototype there is one. (An `s32`
  local with the `s32` prototype is 0 too, with the `s16` prototype 525.) The callee's own C is `void` with a bare `return`, so
  its type can't be copied from there.
- `if (y != 0.0f) { y -= n * 2; } else { y -= 2.0f; }`, not `y -= y != 0.0f ? n * 2 : 2.0f;`: 415. Each arm's store ends its block, so the target
  stores the member and loads it again after the next test; the conditional keeps it in `$fv0`.
- `if (top >= g) { h = top; } else { p = NULL; }`, not the test the other way round: 260 (`bnel` with the store in its slot).
- `f32 t = n; t *= c ? 0.5f : 0.6f;`, not `f32 t = n * (c ? 0.5f : 0.6f);`: 10. The conversion then goes straight into `$fs0`.
- `h > ground && ..` for `ground < h && ..`: 20 (which halfword is extended first).
- `dt = last != 0 ? now - last : 1;` or the same as `if`/`else`: 0; m2c's default first, `dt = 1; if (last != 0) { .. }`: 15 (`$a1` or `$v1` for `last`).
- The vector of the last arm declared in that arm: 8 when it is at the top (it then takes the slot below an addressed float).
- A halfword vector given its own slot in its block while the word vector it shares a slot with stays at the top of the function: 33.

Worse spellings of the scaled count: both products written in arms 2140; the factor picked into a local first 1135, or after the
conversion 220.

Library, from each of those sources: `default_into_else` (15), `conjunct_relational_mirror` (20), `declaration_scope_sink_all_addressed` (8) and
`else_single_arm_swap` (260) already reach 0. Three had no family among the 700 children judged and are new rules in decomp-repair
#7475: `halfword_result_copied_word_callee` (595 and 525 to 0), `compound_choice_step_per_arm` (415 to 0),
`count_times_choice_scaled_in_place` (10 to 0). The 33 needs each frame buffer declared in the block that uses it, which is on the repair list.

From m2c's own draft (9589) the library stalled for want of these, now rules (decomp-repair #7506, #7531, #7562, #7581):

- `m2c_split_frame_vector_joined`: `f32 sp18[2]; f32 sp20;` is one three-float record (9549), which lets
  `m2c_frame_vector_copy_scalars_joined` see `sp38 = v.x; sp3C = v.y; sp40 = v.z;` as a record copy (7630).
- `unsigned_double_ladder_into_read`, extended to the interleaved, doubled and `if`-test ladders (6400).
- `m2c_rescheduled_sign_extension_dropped`: `(v = s << 0x10, (cond))` with a `goto` that repeats the shift is GCC's
  sign extension scheduled into a delay slot; the value is `s` (1810 -> 1180).
- `m2c_u32_count_scaled_by_default_choice`: a ladder whose read comes after the factor's default and override (1180 -> 960;
  folding that ladder alone is worse, 2400).
- `loaded_local_stepped_in_each_arm`: `t = m; if (c) r = t - a; else r = t - b;` is `r = m;` stepped in each arm (960 -> 930).

With them the untouched draft reaches 0 by library steps alone, with no wrapper or phantom local. The chain was run in stages, with a
new rule applied by hand-picked order between them; no single uninterrupted greedy run was made. Before the last two rules
it also reached 0, but only with `do { } while (0)` around three statements: such a wrapper marked a shape still to be found.

Controlled figures from one function, in the isolated judge; the reasons given are read from the rows, not from the compiler's dumps.
