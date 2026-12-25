---
title: GCC 3.0 ARM code under -mthumb-interwork makes a sibling call only to a function defined earlier in its file
kind: finding
compiler: gcc-3.0-gba (GCC 3.0) -O2 -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: ARM functions (no `-mthumb`) of a GBA game built with GCC 3.0,
set to agbcc_arm. Some end in a restore and a branch, `ldmdb fp, {r4, r5, fp, sp, lr}; b callee`, where the candidate has `bl callee;
ldmdb fp, {..}; bx lr`.

The rule (`arm_function_ok_for_sibcall` in the compiler's `arm.c`): with `-mthumb-interwork` a public callee that has not been written
out yet in this file may be Thumb code, so it is called with `bl`. The original file defined the callee first. Judged alone, a function whose
only exit is that branch is exact without `-mthumb-interwork`, since it has no `bx lr` for the flag to change; that is a way to judge one
function, not how the file was built. With the callee's matched C in front, the first two rows were exact under the full flags too.

| function | flags as built, alone | without -mthumb-interwork, alone |
| --- | --- | --- |
| two calls, 23 instructions | 1020 | 0 |
| three calls, 28 | 1080 | 60, then 0 with `f(x, y, k); f(x, ++y, k); f(x, ++y, k);` for `y++` |
| a rectangle outline, 35 | 1805 | 845, then 0 with the `u16` parameter's store written before the base's |

Source shapes that decided the others (isolated judge, plain C from the target; the app recorded 0 for each):

- A rectangle fill (430 -> 0): the row pointer steps before the inner loop (40), and the inner counter is the `x` parameter, dead after the address.
- A run writer (700 -> 0): one `u16 v` holds the first byte, the fill value and the last halfword's kept high byte.
- A column writer (10 -> 0): `v = *p & 0xFF00; v |= G; *p = v;` for `*p = (*p & 0xFF00) | G;` (which operand's register `orr` writes).
- A glyph blitter, 136 instructions (1860 -> 60 -> 0): `(v & 0xFF00U)` on an `s16` local keeps `and #0xff00` where the signed mask becomes
  `bic #0xff`; then the buffer parameter is the cursor itself and the two byte locals are declared in each row loop (together: the
  parameter alone 225, the locals alone 60).

Failed experiments: ten other spellings of the blitter's start address (index, halving, an offset local, a `u32` buffer) all stay at 60,
with `add r0, r0, r2` before `mov r1, r3`: the first scheduler prefers the `add` while the buffer parameter dies in it.

decomp-repair has the rules `arm_signed_local_high_byte_mask_unsigned`, `arm_buffer_parameter_stepped_in_place`,
`arm_byte_pair_locals_in_each_arm_loop`, `arm_row_fill_counter_in_dead_parameter`, `arm_halfword_high_byte_kept_or_staged` and
`arm_three_calls_argument_preincrement`.
