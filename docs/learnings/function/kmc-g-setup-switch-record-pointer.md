---
title: a launcher setup switch stores each record's address through one pointer local (KMC GCC 2.7.2 -O2 -g)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-24
---

A 281-instruction N64 function: a jump-table switch on an object's type, whose arms set up one of five 0x28-byte
launch records and store the record's address into the object. Saved best 11325 under the function's profile,
a closer attempt 10120 under `-g`, the profile of its eight nearest matched neighbours.

A typed rewrite was exact at the first judged variant of the pointer form: a `LaunchState *state` local set in every
arm (`state = &D_A;`), every field written through it (`state->m0 = 0; ...`), `obj->state = state;`, and each arm's
whole tail written out (cross-jumping merges them). cse folds `state->field` to the absolute symbol address, so only
offset 0 keeps the saved register, which is the target's `lui/addiu $s1; sw $zero, 0($s1)`.

From m2c's draft the same is reached by `goto_arm_tail_inline` then rule `arm_stored_address_through_pointer_local`
(7080 after inlining, 0 after the rule; from both the saved best and the closer attempt).

Failed: separate scalar externs with each arm's address stored directly (23073); the record globals written by name
(`D_A.field`, 10950) build the address in `$a0`/`$v0` instead of the saved register.
