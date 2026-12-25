---
title: IDO 7.1 ncc: a stage update stuck at 2871 in C is C++ with inline float accessors, nested tests and block-scoped locals
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
families: [cpp_float_member_inline_accessors, cpp_two_test_if_nested, m2c_float_member_reread_past_test, declaration_scope_sink_all]
---

## Case

`updateStageSequence` (was `func_802A0EC0`, 411 instructions) in an N64 game, recorded under `ido-7.1`, best 2871 after 88 attempts.
It is C++ and exact under `ido-7.1-ncc` with the same flags. Two signs in the target that the C front end never gives:

- `if (A && B)` as `bc1fl L+4; lbu` for the first test and `bnez $t6, L; nop; jal` for the second: a plain branch with an empty slot.
  C gives `bnel` there, with `&&` and with nested ifs alike (400 points).
- one virtual call whose vtable pointer sits in `$s0` (`lw $s0, 0x210($s5); lh; lw $t9; jalr $t9`) though nothing reads it after
  the call. C puts it in `$v0`; only a dead `if (vt) {}` after the call moves it.

## Source change and measured result

All scores from `fast_judge.py`; the 0 is the app's own.

Typed from the target, in C under `ido-7.1` (5.3 scored the same on the two it was tried on): 1245 at the first compile, 1155 with one
float local for the member read twice, 496 with the read in the test spelled on a word address. Then as C++ under `ido-7.1-ncc`:

1. `if (A && B)` as `if (A) { if (B) { .. } }`: -400.
2. The virtual call on a member of a class *derived* from the one that has the virtuals (`p->body.getMtx(&m)`): goes through the
   vtable. On a member of that class itself, ncc calls the method directly. 27 stack rows left.
3. The update `veh->sub.setSpeed(veh->get() - dt); if (veh->get() < 3600.0f) { f(veh, veh->get() + 60.0f); }` through inline
   accessors, no locals: 27 -> 11, the frame's size right.
4. Every local declared in the block that uses it: 11 -> 0. ncc places homes scope by scope, the inlined calls' temporaries between
   them.

Without step 3, plain member accesses score 445. The setter alone gives 145, the getters alone 555, setter with the getters of the
difference and the sum 0; whether the test reads through the getter does not matter.

In C the same block is one float local for the first and third read and `*(f32 *) ((s32) veh + K)` in the test. A second function with this
block (`updateDoorAnimation`, plain `ido-7.1`) had been matched with a `volatile` read; with this spelling it is 0 too, and 175 with neither.

## In the library

decomp-repair #5772: `cpp_float_member_inline_accessors` (445 -> 0, or 845 -> 400), `cpp_two_test_if_nested` (400 -> 0),
`m2c_float_member_reread_past_test` (m2c's untouched drafts, 3722 -> 3262 and 2651 -> 2251). Not there yet, on the repair list: turning the C draft
into C++, and `declaration_scope_sink_all` for locals whose address is taken (its child here is 15).

## Failed experiments

- Free inline functions (`set_speed(&veh->sub, ..)`, `get_ac(veh)`) in place of member functions: 445 to 650.
- Pads for the stack rows: ncc gives an unused local no home, so all 11 rows stayed.
- The float results of the three nested calls held in locals: frame 8 bytes too large (one shared local: right size, 11 rows).

## Evidence level

One C++ function for steps 1 to 4, each measured alone; the C spelling of the reread on two functions.
