---
title: Four functions after the ray helpers, exact from one typed rewrite and a few statement moves (4040 to 8257 -> 0)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

What the functions looked like and the exact compiler and flags: four functions of the N64 file of `ray-and-box-helpers-typed-records.md` (313 to
390 instructions, the flags above): a falling body's step, a health meter, a way round a box, a ray against an ellipse. Their saved bests were
m2c's drafts at 4609, 4040, 5943 and 8257. Each was written once from the target with records; the first compiles were 3385, 2140, 755 and 1752.

The source changes that decided them (`fast_judge.py`, then the app), each one an edit on the typed form:
- **A truncated float stored in a halfword.** `trunc.w.s; mfc1; trunc.w.s; mfc1; sh; jal; sh`: `c.x = f;` on an `s16` member (or `(s16) f`).
  m2c's `(u16) (s32) f` makes a word first and stores each before the next is moved: 270 -> 0. `(u16) f` is another conversion (4050).
- **Both arms store.** One `lui; mtc1` constant apart, both arms load constants and jump into common multiplies and one store: the source has
  both stores in each arm and jump2 merged the ends (3385 -> 530 with the time kept in a local and `rate` as a conditional divisor).
- **A raw result beside its extension.** `sll $v1, $v0, 16; sra $v1; move $a1, $v0; ... sh $a1`: the callee returns `s32` and the
  local is `s16` (530 -> 400).
- **`beql $a0, $v0, join` with the `sh` in its slot.** `if (g != K) { .. } else { g = h; }`, not the `==` arm first (400 -> 0 with the above).
- **`addiu $v0, $v0, -0x3C; subu $v0, $t0, $v0`.** The product less its constant is a value of its own, in the narrow local that held the difference:
  `d = a - b; d = n * (d / 4) - 60; h = a - d;`. Inside one expression GCC folds it to `a + 60 - n * ..` (430 -> 0; a new `s32` local changes nothing).
- **`move $v0, $v1` before two `sh`.** `a = b = x / y;` and then a read of `b` (290 -> 0; two statements leave the copy out).
- **Two `sub.s` before the first `trunc.w.s`.** `dx = a - b; dz = c - d; if ((s16) dx == 0 && (s16) dz == 0) return 0;` (755 -> 0; in place, the
  second subtraction is behind the first test).
- **The neighbour inlined again.** The helper that sets up a ray, as `static inline` unchanged, is the first third of the box function.
- **`ABS(x) < ABS(y)` as macros.** The second one appears as two compares, one per sign, with labels in m2c's draft; the macro gives them.
- **A guard per return.** `if (y < lo) return out; if (y > hi) return out;` instead of one `||` moves the hidden result pointer from `$s6` to `$s5`:
  each return of the record reads that pointer, so one more return raises its priority (35 -> 0).
- **Order of independent products.** Three products of the same two floats are allocated in written order: `x * x` before `z * z`, the dot product after
  the sum it is taken from (140 -> 35).

Repairs, all decomp-repair rules: `sentinel_guard_ladder_flattened`, `halfword_store_direct_float_conversion`, `float_carriers_into_arm_stores`,
`halfword_difference_guard_locals`, `quarter_difference_product_one_local`, `arms_common_divisor_after_join` (#6764),
`arm_quotients_equal_tails_joined` (#6769), `goto_if_body_tail_copied_return`, `frame_rate_magic_divide_arms` (#6782),
`flag_ladder_default_in_every_arm`, `goto_shared_part_range_guards_return`, `stale_pointer_constant_argument_dropped` (#6796),
`frame_zero_stored_pair_vector_ends`, `frame_addressed_pair_vector_ends` (#6814), and `hidden_result_frame_array_record_return` fixed to take the array
that is returned (#6784). With them the library takes the meter from its saved best to 0 (4040 -> 2150 -> 1715 -> 720 by one child each, then
three steps of `--families all`) and the falling body to 135, two edits from 0; the ellipse test stops at 1549 (its frame records are on the repair
list) and the box function at 2475 (the inlined neighbour is on the list too). The library already had the callee's wide return
(`callee_return_wide`), the chained store (`copy_chain_assign`) and the split guard (`or_exit_split`).

Failed experiments that would otherwise be repeated: a conditional expression for elapsed ticks (`c ? t / 6 : t / 5`, tested in place) gives the
test in both arms; an `s32` set in the two arms and tested once is the target (2140 -> 720).

What is controlled evidence and what is one function: the scores are each one edit undone or added. One source file of one game.
