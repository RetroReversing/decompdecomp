---
title: Two products a row in an inlined rotate, beside others with three, is the one helper under -ffast-math
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64 -ffast-math
evidence: verified
date: 2026-12-26
---

An N64 game's 518-instruction ledge-swing handler rotates several stack vectors by a 3x3 matrix. Where the vector is
`(0, y, z)` the target has two products a row, elsewhere three. The saved best (170, 295 with the literals written out)
explained that with a second inline helper of only the y and z terms, reading the vector through `volatile`.

The source calls one plain helper, `out->x = in->x * m[0][0] + in->y * m[0][1] + in->z * m[0][2]; ..`, for every vector,
and the function was built with `-ffast-math`: `v.x = 0.0f` is still a known zero at the helper's first read, so its
three products fold away. The y and z zeros are not folded: they are stored (`sw $zero, 0x1C($sp)`), read back from the
stack and multiplied.

The sign: two products a row only where the x component is zero, with that zero still stored. Try `-ffast-math` for the
function before writing a second helper or a `volatile` read. A function whose vectors all have x nonzero says nothing
about the flag: two 149-instruction neighbours with the same helper and `(-64, 0, z)` vectors score 0 with and without it.

Measured with the exact judge on the same C: 7745 with `-fno-fast-math`, 0 with `-ffast-math`. The saved best scored 295
with either flag, because its helper had nothing left to fold: a flag trial on it could not show the flag.

Two things the match also needed or did not need:

- `v.x = 64.0f;` written again before the second rotation that keeps x: without it 130, with it 0 (library rule
  `vector_component_set_again_before_second_call`).
- The target reads the zero x back from the stack into a call-saved register (`lwc1 $f20, 0x18($sp)`) and stores it to
  three members after a call. That needs no `volatile` read and no local: `velocity.x = 0.0f;` for each member gives it,
  0 like `zero = v.x;` before the call. Reading `v.x` at the stores scores 5137 (v has been overwritten by then).
