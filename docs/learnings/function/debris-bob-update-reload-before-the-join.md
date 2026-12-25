---
title: a bobbing object's update - a member reloaded at the end of the init block keeps it in $f0 (IDO -O2)
kind: function
compiler: IDO 7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul (IDO 5.3 gives the same bytes)
evidence: verified
date: 2026-12-25
---

What the function looked like: a 493-instruction N64 update of a drifting object, floats throughout. A first-time init block with
two `if`s inside it, an angle and a matrix, a five-case `switch` (a jump table) that rolls, pitches and bobs the object, and a virtual
call at the end. The saved best was 13466. The prologue looked like C++, but `ido-7.1-ncc` makes a `beq` chain where the target has
the jump table: 6995 to 7054, against 0 as C.

What matched it, each step measured from the one before with the project judge under the project's own profile:
- `/ 2` and `* 2` with an integer 2: 7721 -> 5873 for the products (`2.0f` stays in a register, the integer is remade at each use).
- `(f32) roll * p->rollAmp` on a local that already is an `f32`: 3630 -> 3285. The cast generates nothing, but the operands
  come out in the written order: `lwc1 $f6, 0x60($sp); lwc1 $f8, 0xF4($s0); mul.s $f2, $f6, $f8`.
- `z = p->z;` as the last statement of the init block, though nothing reads `z` afterwards: 3285 -> 1620. The target keeps `p->z` in
  `$f0` from the entry to `p->prevZ = p->z;`, and uopt does that only when the inner `if` and the outer one have a join block each.
  An empty `else {}` or a two-label `switch` on the inner test split them too, and scored worse (2485 and 2319).
- the literal store last in each init arm, the angle stepped in its own statement, `x = roll * amp; y = pitch * amp; x += tilt;`,
  and the object's offset first in the virtual call's sum: 1620 -> 70.
- `p->prevZ = p->z;` after the angle's two statements: 70 -> 10.
- `halfPi = 1.5707963f; p->timer = (f32) halfPi * p->rollPeriod * 3.0f;`: 10 -> 0. Without the cast 10. The local fills the
  frame's one free word and the cast loads the constant first.

Failed experiments: `p->prevZ = z;` (4831); a local for the matrix's address (4990); `z` loaded before `x` and `y` (4111); taking
out the jump table, the constants or the calls did not change whether `p->z` stays in `$f0`.

The library reaches 0 from m2c's untouched draft (14350) in three stages, with six new decomp-repair rules:
`m2c_float_member_webs_unnamed`, `m2c_float_factor_named_before_arms`, `ido_literal_store_after_member_scalings`,
`ido_float_sum_stepped_after_next_store`, `ido_float_local_factor_cast` and `ido_literal_first_factor_cast_local`. The integer 2, the
record view, `float_literal_global` and the frame gap were there already.

What is controlled evidence and what is one function: the reload, the casts and the named constant were each undone alone from the
exact source (1920, 715 and 10). Every score is from this one function.
