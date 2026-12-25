---
title: IDO -O2, the SDK's look-at reflection lights: vectors normalised in place, one length local first, FTOFRAC8's literal 127.0
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 252-instruction N64 function that takes an eye point, a target point and an up vector and fills two 16-byte light records:
three `jal sqrtf`, each followed by `c.eq.s` with zero and a `div.s` (or 255.0 / -255.0 when the length is zero), cross
products between them, then six `mul.d` by 128.0 clamped with `c.lt.d; bc1fl` against a rodata double, `trunc.w.d; sb`, and
a run of byte stores of 0 and 0x80. It is libultra's `guLookAtReflect` with the matrix left out and a guard round each
reciprocal. A searched best stood at 6659 after 90 attempts, full of `register` temporaries, copies and `do { } while (0)`.

Written from the SDK's published C it was 0 at the first compile, under ido-7.1 and ido-5.3 alike (isolated judge; the app
confirmed the 0 under 7.1): `len` declared first, then the six components; each vector set, normalised with `x *= len;` and
used by its own name; the up vector kept in the parameters `xUp`, `yUp`, `zUp`; `len = sqrtf(..); if (len != 0.0f) { len =
1.0f / len; } else { len = 255.0f; }`; `FTOFRAC8(x)`, `((s32) MIN((x) * 128.0, 127.0) & 0xff)`, for each direction byte; the
light bytes unsigned.

What each part is worth, undone alone in the exact source or in the rewritten draft:

| change | score |
|---|---|
| the bound as the rodata global, not `127.0` | 3036 |
| the last direction byte stored after the constant bytes, where the target's `sb` stands | 1415 |
| `sqrtf` declared `f32 sqrtf();` | 1385 |
| the 0x80 bytes stored through `s8 *` and no `& 0xff` in the clamp | 200 |
| the `& 0xff` left out alone (it leaves no instruction, only takes a temporary) | 50 |
| `len` declared after the components | 19 |

From m2c's untouched draft the library now gets there alone (decomp-repair #5853 and the shipped
`spilled_scalars_declared_last`): `sqrtf_leftover_register_arguments` 15938 -> 9669, `m2c_byte_store_full_mask_unsigned` 9529,
`m2c_spill_slot_copies_read_as_source` with `m2c_float_triple_normalised_in_place` 3188, `m2c_sdk_signed_fraction_bytes` 19,
declarations 0.

What would otherwise be repeated: m2c's `sp20`, `sp24`, `sp2C`, `sp30` and `sp34` are not locals but uopt's spill slots, two of
them used for two values in turn, so naming a variable after such a slot is wrong. Taking the copies apart scores worse by
itself (9529 -> 11359) and only pays with the vectors in place. A rule that does it for copies inside arms and loops loses
assignments (2836 -> 51320 on another function's draft).
