---
title: An N64 homing object is C++; the target's position named before the differences, step pairs in their own blocks
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 454-instruction N64 update of an object that turns towards a target: the target's position from one of two sources
(one a virtual call), yaw and pitch towards it with guards against a zero distance, an optional lead by the angles'
rate of change, both steps clamped to a turn limit, and a second mode that wobbles at random. The recorded profile was
C, `ido-7.1` with the same flags. The source is exact under both `ido-7.1-ncc` and `ido-5.3-ncc`. The C profiles were
not tried: the source has a class with virtual methods. The sign of C++ is that virtual call and a matched C++
neighbour in the same file (`ido71-ncc-path-follower-quotients-written-out.md`), whose record types fitted.

The source change, and the measured result before and after (scores, the judge used):

By hand, `fast_judge.py`, typed source written from the target, each step on top of the last:

- the object's own three coordinates in locals, set before the three differences and declared above the target's:
  2513 -> 1128;
- the clamp's arms as `if`/`else` assignments, not one `?:`: 1128 -> 878;
- the limit in two statements, `limit = turnRate * dt; limit *= speed / maxSpeed;`: 878 -> 87;
- the two rates of the lead, and the two wobble steps, declared in the block that uses them: 87 -> 83;
- the random number and `speed / maxSpeed` as locals of the function, the turn rate read from the member at each use:
  83 -> 0.

From m2c's untouched draft the library now gets there with rules alone (decomp-repair #6041). Five steps before it compiles
(`cpp_vtable_slot_calls_as_virtual`, `unset_float_result_read_past_statements`, `m2c_address_webs_share_float_slot`,
`cpp_null_member_store_zero`, `ido_unit_as_ncc_unfolded_double`), then `prove_chain.py` in two stages of picked
families, 6619 -> 2 -> 0. The largest single steps are `m2c_twin_of_spilled_product_named` (m2c names only the
spilled one of two like products; both were locals) and `m2c_position_members_named_before_differences`.

Failed experiments that would otherwise be repeated:

- With those locals the frame is decided by scope, not by order alone: only the turn rate at function level leaves 30,
  the random number alone 16, the turn rate and the ratio 12. The turn rate at function level with the limit's local
  reused for the random number is exact too, so the score does not say which of the two the original had.
- A local for `speed * dt`, used by the move: 310.
- On the drafted source, naming only one of the two product pairs leaves 745 or 3074; both, 75.
- m2c's leftover names each hold a frame word and the frame is rounded to 8 bytes, so dropping them one at a time goes
  71, 87, 71, 87 and the last one gives 0: a greedy chain stops at 71.

What is controlled evidence and what is one function:

The scores are measured on this one function.
