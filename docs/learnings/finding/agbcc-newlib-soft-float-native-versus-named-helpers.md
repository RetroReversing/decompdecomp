---
title: agbcc newlib float maths: what a named soft-float helper changes against the native operator (operand order, store address, ternary)
kind: finding
compiler: agbcc -O2
evidence: verified
date: 2026-12-25
---

Nine newlib single-precision functions of a GBA game (`cosf`, `sinf`, `__ieee754_rem_pio2f`, `__kernel_cosf`,
`__kernel_sinf`, `__kernel_rem_pio2f`, `fabsf`, `floorf`, `copysignf`) are the published source with its
`GET_FLOAT_WORD`/`SET_FLOAT_WORD` unions. `0x3F490FD8`, `0x7F7FFFFF`, `0x43490F80` and `0x31FFFFFF` compares name them.
Those that call end in `pop {pc}` or `pop {..., pc}`: plain `agbcc -O2`, set per function (the project uses
`-mthumb-interwork`, which leaves only `pop {r1}; bx r1` wrong: 105-510). The leaves match either way.

A native float operator links only when the project knows the libgcc name (`__addsf3`); a helper still under its
address name is declared `float f(float, float) __attribute__((const))`. The two are not the same to the compiler:

- **Constant operand.** Native `C + z * r` puts the constant second (`ldr r1, =C`). A named call keeps the written order,
  so `add(C, mul(z, r))` adds an `adds r1, r0, #0` and loads `r0`: write `add(mul(z, r), C)`, `mul(x, 0.5f)`.
  Subtraction keeps its order (the kernels: extra moves everywhere -> 0; `floorf` 20 -> 0).
- **Store of a converted value.** `a[i + j] = (float) n` computes the address before the call and keeps it in a saved
  register; `a[i + j] = conv(n)` computes it after. Use the native cast, or hide the call in a statement expression
  (`({ float t = conv(n); t; })`) or behind a pointer local (`__kernel_rem_pio2f` 6646 -> 5376, one site of four).
- **`y[0] = (c == 0) ? v : -v`.** Native negation stores `v` first and overwrites it (`str r2, [r1]; ... bne`). With a named
  `__negsf2` it is a two-armed choice; write `y[0] = v; if (c != 0) y[0] = neg(v);` (3206 -> 0 for the three sites).

Failed: chaining the store (`fw = a[i] = conv(n)`) does not move the address before the call (6646, unchanged).
Scores before the profile change are the app's; the rest are the isolated judge's at `-O2`, confirmed by the app at 0.
