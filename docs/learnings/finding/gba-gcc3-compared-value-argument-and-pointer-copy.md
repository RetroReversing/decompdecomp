---
title: gba gcc3 compared value argument, void callee order and a switch list loop
kind: finding
compiler: gcc-3.0-gba
evidence: verified
date: 2026-12-26
---

Three functions of one GBA cheat device (Thumb), flags `-mthumb -mthumb-interwork -mcpu=arm7tdmi` with the level below.

- A compare operand loaded into r1 before a guarded call that only sets r0 is that call's second argument
  (`if (*p != skip && f(buf, *p) != 0)`). `-Os`, 70 instructions: 10 -> 0. With it, `-Os` needed no `volatile`
  read, where `-O2` needed one for the loop test and still left 55 (a `sp` pointer and a value swapped between r6 and r7).
- A callee declared `void` has its first argument copied first; declared `s32` it is copied after the others
  (`mov r1, ..; adds r2, ..; mov r0, r8; bl f`). `-O2`, 84 instructions: 60 -> 0.
- A `while` loop around a `switch` hoisted `0x0FFFFFFF`; a guarded `goto` loop did not, the switch scrutinee read
  through `volatile` gave the second load under the label, and `{ u8 *q = p++; *q = f(); }` the `adds r4, r6, #0`
  before the store. `-O2`, 88 instructions: 1750 -> 1045 -> 825 -> 0.

Failed: a 28-bit bit-field for the mask (shifts, not `and`); `*p++ = f();`, a `u8 *q = p;` copy, and `static inline`
helpers for the store (all leave the copy out). One function each; not controlled experiments.

Rules in decomp-repair: `thumb_compared_value_call_argument` (#7115), `thumb_void_callee_returns_word` (#7124),
`thumb_switch_loop_as_guarded_goto`, `thumb_switch_scrutinee_volatile_reread` and
`thumb_stored_call_result_postinc_pointer_copy` (#7152).
