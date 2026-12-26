---
title: Six typed rewrites and what decided each: row order of an inlined transform, a set-up's store order, a conditional address (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

Six functions of one N64 game, SN GCC 2.8.1, flags above, all matched in the app. Some of the saved bests were partly
wrong programs (a time step added twice, `fabsf` for `sqrtf`), so a typed rewrite from the target (records, real `switch` and `for`, literals in place) came first and
brought them near; the edits below decided the rest.

The source change, and the measured result before and after (isolated byte judge; the app's match confirms each 0):

| Function | Start | What decided it | Score |
|---|---|---|---|
| light collector, 162 instructions | 2130 | inlined point transform: `ox = X; o->y = Y; oz = Z; o->x = ox; o->z = oz;` instead of three stores in order; `sqrtf` where the best had `fabsf` | 2695 -> 0 |
| door state machine, 1361 | 815 | `d->v = *(c ? &p->a : &p->b);` instead of `c ? p->a : p->b` | 6010 -> 0 |
| the same | | `d->f = s->h; d->f ^= 0xC;` instead of `d->f = s->h ^ 0xC;` | 5300 -> 0 |
| camera update, 677 | 970 | position sums before the rotation and zero stores; first vector's zero chain before its angle; second vector as three stores x, y, z | 1320 -> 0 |
| sprite particle, 196 | 1935 | the angle's step written before the size's division | 915 -> 0 |
| sphere test, 209 | 340 | vector length on the members, and `sa[3] * sa[3]` written where it is used | 40 -> 0 |
| model explosion, 640 | 1005 | see `finding/load-through-a-local-set-again-is-issued-first.md`; flag stores one by one (980), `(n < 0x80 ? n : 0x80) > i` (820) | -> 0 |

The conditional address shows in the target as two `addiu` from one base in the arms and one load at the join. The
halfword exclusive or shows as `lh; xori; sw`; one statement gives `lhu; xori; sll 16; sra 16`.

Failed experiments that would otherwise be repeated:

- Camera: moving the sums alone leaves 1320; with the first chain turned it is 170. The parts do not pay alone.
- Sphere test: the member reads alone give 200, the square alone 40.
- Transform: three plain stores in any order gave 2676 at best; the first two rows held and the second stored first, 1895.
- A wrong jump-table label does not show in the isolated judge: the explosion scored 0 there and 2850 in the app. Read
  the table's words from the ROM and compare them with the labels before submitting.

What is controlled evidence and what is one function:

Each row is one function, measured by changing only that edit in otherwise exact C (camera and sphere test: from the
saved best). As rules in decomp-repair (#6704): `inlined_transform_second_row_stored_at_once`,
`float_abs_read_as_square_root`, `conditional_member_read_through_address`, `member_copy_then_xor_in_place`,
`position_sums_before_rotation_zero_stores`, `vector_length_components_and_square_inline`.
