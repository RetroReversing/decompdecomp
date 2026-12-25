---
title: IDO 5.3 -O2, a fixed-point matrix passed by value from 0x8($sp), a loop left at its last element, and a one-line pop loop (from m2c's draft 7417 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

## Case

A 211-instruction N64 routine that walks a model's parts, pushes each part's matrix and tests a segment against it. Saved under `ido-7.1` with a
best of 7011 (`-O3` the same, `-O1` 21695). Two signs named `ido-5.3`: the block copy through `$at`
(ido53-at-block-copy-decides-the-compiler) and a matched sibling, 73% alike, on that profile.

## Source change and scores (exact judge, all under ido-5.3)

Written from the sibling's C with typed records: 60 at the first compile, then 0.

- `for (j = 0; j <= n; j++) { popMstack(); pushed--; }` on ONE line: 0. The same body on lines of its own: 60 (`slt` before the second counter's
  `sll`, where the target has it after). `pushed--` in the `for` header: 20. `n >= j` for `j <= n`: 60, no change.
- `lw $a3, 0xC($sp); jal f; lw $a2, 0x8($sp)` after a copy of 0x40 bytes to `$sp + 8`: the record is passed by value as the second argument, and
  it skips `$a1` because it holds 64-bit members (the SDK's `Mtx`). A record of words alone would start in `$a1`.
- `if (!ok && (part->flags & 2)) { continue; }` gives the `bnel` that steps the counter in its slot; the same test as an `if` round the body, 664 against 136.
- `$a2`/`$a3` held in `$f28`/`$f30` between entry and a call that takes them back in `$a2`/`$a3`: `f32` parameters (3676 -> 2463).

From m2c's draft (which does not compile until the first step), decomp-repair rules alone, each the best child of its step:

| step | score |
|---|---|
| `record_argument_by_value` (widened: the record as second argument) | 7417 |
| `m2c_goto_loop_skip_arm_for_guard_break` (new) | 4720 |
| `m2c_passed_matrix_translation_words` | 2544 |
| `m2c_word_parameters_passed_on_float` (new) | 1313 |
| `m2c_flag_comma_preset_if_else` (new) | 353 |
| `m2c_arm_scaled_last_store_in_place` (new) | 156 |
| `m2c_pointer_table_sum_subscript` (widened: a narrow field as the index) | 53 |
| `guarded_do_while_second_counter_one_line_for` | 33 |
| `m2c_spill_copy_offset_frame_fold` (new) | 17 |
| `ido_sp_frame_gaps` | 0 |

## Failed experiments

- `ido_sp_frame_gaps` or `ido_sp_declaration_order` before the unnamed locals are gone: the frame can't be made to fit (stuck at 16 to 136).
- The spill copy folded, the offset local inlined or the unread scalar dropped alone: the score does not move (stack rows count one each however
  far off), so they are one child of `m2c_spill_copy_offset_frame_fold`.

## Scope

One function; its sibling has the same loop body on one line. The spellings were compared under one compiler with everything else equal.
