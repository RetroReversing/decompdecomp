---
title: IDO 5.3 -O2 missile set-up, C with one vtable local though its signs read as C++; a five-case jump table rules NCC out (3411 -> 0, and from m2c's draft)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul (project default ido-7.1)
evidence: verified
date: 2026-12-25
families: [ido_virtual_calls_vtable_saved_local, m2c_unread_virtual_call_results_void, m2c_unfolded_literal_scale_float_locals, m2c_colour_arm_stores_one_line, m2c_switch_subject_member_in_place, m2c_saved_parameter_overwritten_in_place, m2c_parameter_float_store_before_constant_stores, ido_spilled_parameter_sum_in_place, m2c_stored_call_result_member_reread]
---

What the function looked like and the exact compiler and flags:

`func_802D0754` of `aero-fighters-assaul` (N64, 274 instructions): copies a matrix, takes a drawable, makes nine virtual calls on two
members, sets a white tint through `1.0f * 255.0f` and one of two trail colours by a `switch` on 1..5. 76 attempts under `ido-7.1` had
stopped at 3411. It has three signs that elsewhere meant C++: a vtable pointer in `$s0` for one call each, a real `mul.s` of 1.0 by 255.0,
and inline-setter colour stores.

The source change, and the measured result before and after (`fast_judge.py`; the app then recorded 0):

The same typed program, before any tuning:

| source | profile | score |
|---|---|---|
| C++ classes, real virtual calls, inline setters | ido-7.1-ncc | 2988 |
| the same with one store moved | ido-7.1-ncc and ido-5.3-ncc | 3198 |
| C, one `VEntry *vt` local set again before each call | ido-7.1 | 2725 |
| the same C | ido-5.3 | **110** |

What NCC could not do is the `switch`: five labels in the order 1, 3, 5, 2, 4 have a jump table in the target, and NCC compares label by
label. That held for every form tried (sorted labels, six labels, an unsigned subject, a body for each label, the parameter as subject) and
for eight dense labels in a small test file. No matched C++ function of this game has a jump table; 98 matched C ones do.

From 110 under ido-5.3, each line on top of the one before:

- the 0.5 of the arms in the function's other float local, not in one of its own: 93;
- `f5C = 0.0f` stored between the two parameters' stores as as1 left them moved one store later: 33;
- the mode set last, on the same source line as the four channels (an inline setter or macro): 13;
- 1.0f in a float parameter no longer needed (`life = 1.0f;`, as this game's `initEffectObj` does) and not in a new local: **0**. A new
  local is one word too many in the frame; which float parameter makes no difference.

Rules:

- A jump table from a handful of labels says C, also beside signs of C++. Ask this before writing classes.
- `(s32) (1.0f * 255.0f)` folds under ido-5.3 as well: the 1.0 is a variable. `1.0f * (0, 255.0f)` still loses the factor of 1.0 (the 0.5
  survives).
- A virtual call cast to return a word (`M2C_UNK (**)(..)`) defines `$v0`. With `void (**)(..)` the colours' two converted values
  changed places between `$v0` and `$v1`: fifteen rows, 75 -> 0, no other edit moved them (field forms, literals, declaration order).
- The vtable pointer read twice from the member without a local: 1845, `$v0` for `$s0`.

From m2c's untouched draft, with the library alone (`prove_chain.py --toolchain ido-5.3 --combine 10`):

`m2c_unfolded_literal_scale_float_locals` 5746 -> 2899, `ido_virtual_calls_vtable_saved_local` 2159, `m2c_saved_parameter_overwritten_in_place`
1130, `m2c_parameter_float_store_before_constant_stores` 662, `vtable_unprototyped_float_zero_arg` 183,
`m2c_unread_virtual_call_results_void` 108, `m2c_switch_subject_member_in_place` 50, `m2c_colour_arm_stores_one_line` 30,
`ido_spilled_parameter_sum_in_place` with `m2c_address_only_frame_matrix_slots` 13, `m2c_stored_call_result_member_reread` 0. The last three
only move the frame, and the frame is rounded to 8 bytes: each alone scores the same or worse.

Failed experiments that would otherwise be repeated:

- NCC puts the vtable pointer after all of a class's own members: members after it belong in the owner, or in a derived class; calls
  through a derived class's pointer took `$v0`, not `$s0`.

What is controlled evidence and what is one function:

One function, exact bytes. The NCC label test is a small file with four switches of five and eight labels.
