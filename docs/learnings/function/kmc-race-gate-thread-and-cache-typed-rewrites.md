---
title: Eleven functions of a racing game (44 to 242 instructions) written once with types, and the one edit each still needed (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

Saved bests of 626 to 2070, most of them m2c drafts or searched forms of one. Each was written from the target with records, `for` loops and the matched
neighbours' types; the zeros are recorded by the app. Exact at the first compile: a chase camera's position (181 instructions, 1055) and a script
module's method table (1102: the only fault was `carUpdateMatrix + 0xF4` for a global of its own). The others, with the first compile's score:

- Asset loader (630 -> 680): `if (kind == 0) .. else if (kind == 1) ..`, not a `switch`: 0. The list walk is `while (node != NULL && !found)`.
- Menu text (666, three workers stopped there): the caller's colour bytes are `s32` parameters passed to a callee with a `u8` prototype. `u8` parameters
  load all the stack bytes first; `s32` ones load and store each in turn (666 -> 0). A `u8` in a record by value gives 0 too. Two steps of
  decomp-repair's `narrow_widening` find it.
- View thread starter (853 -> 513): the thread's stack top is the end of the stack array, `cam->stack + 0x500`, not `&cam->queue`, though both are one
  address. As the queue's address it is kept in a saved register from the call before; as the stack's end it is worked out again: 0.
- Race gate update (626 -> 3115): the distances `dx`, `dz` are the function's own locals set in both arms, and only the angle's rotation is an inline
  (390); `&cars[i].tex` as an argument goes through a local `CarGfx *gfx = &cars[i];` (0).
- Script `||` (1055): the result's type tag is set before the call whose result is checked, not after the check (0 against 360).
- Asset cache (1010 -> 640): the found entry is read once into the pointer the function returns, `mat = T[i].mat; mat->refs++; return mat;`: 0.
- Gate lines (845 -> 805): `v->z` stored before the constant `v->y`, and `op | (F(a) | F(b) | F(9))` with the fields in brackets: 0.
- Histogram step (2070): `h->e[v].b += (dt < 1.0f) ? 1.0f : dt;` 0; the same step in two arms 3020 and 2720.
- Method definition (1700 -> 200): the name table is `u8`, not `char` (`lbu`): 0.

Failed: the stack top as a byte sum on the queue's symbol (853 unchanged, constants fold), or as `(u8 *) &cam->thread + 0x6B0` (535); the
menu text with `s16` coordinates (1325).

Library: decomp-repair #8243, six rules: `thread_stack_end_over_next_member`, `constant_local_set_before_checked_call`,
`element_pointer_member_step_then_returned`, `call_element_member_address_block_local`, `float_floor_step_arms_one_sum`,
`packed_word_opcode_or_fields_grouped`. Each edit above that has a rule is a controlled result: one change to a source otherwise the same.
