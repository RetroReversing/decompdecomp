---
title: IDO -O2 - a vehicle spawn-state reset, C with a jump table, one vtable local for its virtual calls and two for the child objects
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul (ido-5.3 gives the same bytes)
evidence: verified
date: 2026-12-25
---

What the function looked like: 291 instructions (`aero-fighters-assaul/func_802E7914`). Thirteen virtual calls through
tables of `{s16 delta; s16 index; fn}` entries, a 4x4 float matrix a method fills, two child objects woken up, then a
`switch` with cases 1, 2, 3, 10 and 11 that stores float constants to two embedded parts and calls a method of each.
A neighbour in the file (`updateVehicleBounds`) is C++, this one is C.

C or C++, told by the `switch`: written with C++ classes under `ido-7.1-ncc` (9222), the five sparse cases become five
`beq` tests in a row. The target has `addiu $t6, $t5, -1; sltiu $at, $t6, 0xb` and an 11-entry jump table, which is what
the C front end makes of the same `switch`. The rest of the C++ was close, so read this before the call shapes.

From typed C with an entry record for the tables, judged by the app's judge:

- 1519: the first compile, one `vt` local for all calls, float constants in the target's store order (y, z, x).
- 1519 -> 0, three edits made together:
  - both position vectors stored x, y, z. as1 writes `swc1` for y and z first because the two vectors share them, so the
    stores' order in the target is not the source's. Undone alone: 1960.
  - the two child objects and their tables in locals of their own. Undone alone (tables in the shared `vt`): 59, the
    child's table in `$v1` for `$v0`, and the frame two words short.
  - the object two arms fetch apart from the one the middle arm keeps across a call. Undone alone: 29, frame only.

A `0.0f` second argument needs the method's `(void *, f32)` prototype. It comes out as `addiu $a1, $zero, 0` in one arm
and `mtc1 $zero, $fv0; mfc1 $a1, $fv0` in the others, from the same C: no sign of an integer argument.

From m2c's untouched draft, which does not compile, library steps alone reach 0: the calls' prototypes
(`vtable_unprototyped_float_zero_arg`) 13467, constants m2c typed as pointers (`m2c_float_word_typed_as_pointer`) 6427,
`float_literal_global` 3197, vectors x, y, z (`m2c_vector_member_literals_xyz_in_place`) 1687, the matrix
(`m2c_passed_matrix_translation_words`) 307, one table local (`m2c_vtable_pointer_webs_one_local`) 227, then in a second
run `field_pointer_local_read_again` 5 and `ido_sp_frame_gaps` 0.

Failed: all of these families in one greedy run stop at 134, because `field_pointer_local_read_again` is taken before the
tables share a local.
