---
title: A follow camera's typed rewrite, closed by an unsigned count-down tested above zero
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 283-instruction N64 function: a three-way `switch` whose second case falls into the third, a throttled block that aims at
another object, and an angle stepped for a number of frames. Its saved best stood at 1815. Written once from the target with
typed records it was 1705 at the first compile (the app's judge, standalone), then:

- both arms of two `if`/`else` pairs swapped, and a global pointer read through a one-member record so its load stays below a
  store through another pointer: 465;
- `if (ctx->count-- != 0)` on a `u32` as `if (ctx->count-- > 0)`: 155. The first gives `addiu $v1, $zero, -1; addiu; beq`, the
  second keeps the old value and tests it (`addiu $v0, $v1, -1; beqz $v1`);
- `obj->rot.y & 0xFFF` written at both uses, with no local for it (60), and the vector's `y`, which is loaded, stored before its
  two zeros (95 alone): together 0.

Controlled: decomp-repair rule `postdec_guard_above_zero` (#6521) makes 465 -> 155, then `embedded_assign_first_use` 60 and
`independent_statement_swap` 0. From the saved best, 400 judged variants of all families only reach 1745.
