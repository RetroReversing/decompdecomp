---
title: A retry loop round a pointer table: a byte flag, a halfword count and a float passed on in another register
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 116-instruction N64 function: up to eleven passes over a global table of object pointers, each pass a `for` with one of two callees, the
passes repeated while a flag was set. The saved best, m2c's draft, stood at 4371.

Written from the target with typed records it was 55 at the first compile, and only the flag was left: `s32 again` 55, `u8` or `s16` 0
(app's judge: `u8`). With the word flag the loop's own cursor, counter and flag took `$s2`, `$s3`, `$s4` in another order.

What the target shows:
- `mtc1 $a3, $fs0` at entry and `mfc1 $a2, $fs0` before each call: the fourth parameter is `f32`, though m2c calls it a word. It is the
  callee's third.
- `sh $v0, 0x1E($sp)`, then the same value sign-extended into `0x34($sp)` and again into `$fp`: one `s16` parameter used as the limit,
  not two locals.
- `slti; and; bnez`: `again && tries < 11`. Written as `&` it is 420.

A walked pointer (`list++` in the `for` header 785, stepped by `*list++` 825) is not the source here: `D_table[i]` is. A conditional
expression for the two calls is 565.

From m2c's draft the library now gets there: `m2c_word_parameters_passed_on_float` 4644 -> 4025, `m2c_halfword_count_pointer_table_for`
460, `m2c_flag_and_count_loop_byte_flag` 140, `allocation_initialization_order` 60, `m2c_field_record_view` 0 (isolated judge).
