---
title: A sphere against triangle test: m2c names every value IDO keeps across a call, and the frame homes stop the search at 1007 (IDO -O2, 8903 -> 0)
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 284-instruction float routine of a collision library (`func_80213020`, now `sphereTriangleCollide`, aero-fighters-assaul): thirteen `f32` parameters, two edge
vectors, a cross product, three point-to-edge distances and a contact normal, every vector three frame floats passed by address
(`addiu $a0, $sp, 0x8c; jal`). After 56 attempts the best was 1007, with only stack rows and one order row left: frame 0xC0 for 0x98.
IDO 5.3 and 7.1 give the same bytes here, so the function kept its profile.

Written once from the target (`f32 n[3], ac[3], ab[3], rel[3], side[3], edge[3], best[3]; f32 r; f32 dist; f32 d; f32 min; f32 a;`,
one local `d` for the three distances, `-r` and `dist * dist` written where they are used) it scored 420 at the first compile. The
last rows were the order of the loads round `neg.s $fv1, $fv1`: the distance is turned round in place on a line of its own,

    dist = -dist;
    n[0] = n[0] * dist - best[0] * min;    /* not n[0] * -dist - ..: 420 */

and that is 0.

The same match from m2c's untouched draft by the library (the app's judge):

| step | score |
|---|---|
| draft | 8903 |
| `f32 sp8C, sp90, sp94` as `f32 sp8C[3]`, every vector (`stack_run_array`) | 1007 |
| the values m2c copied round calls folded back (`m2c_kept_result_and_folded_negations`, new) | 930 |
| `f32 sp38[3]` of which only `sp38[2]` is left, a scalar (`frame_array_one_element_scalar`, new) | 113 |
| the three distances one local (`float_local_merge`) | 24 |
| declarations in the target's order (`ido_spill_home_order`) | 0 |

What m2c draws that the source did not have, each a copy the compiler made:

- `t = f(..); v = t; if (t < 0.0f) { m = t; sp38 = v; g(..); v = sp38; }` is `v = f(..); if (v < 0.0f) { m = v; g(..); }`.
- `t = -sp40; if (v < t) ..; sp28 = t; .. if (v2 < sp28)` is `-sp40` at each test: the slot lies below the declared locals (0x28 and
  0x2C under a last home of 0x38), so it is uopt's own word for a common subexpression, not a variable.
- `q = d * d; sp3C = d; sp2C = q;` is `d * d` at each use, and `n = -sp3C;` is `d = -d;`.

**Each of these alone is flat or worse** (1007 -> 1007, 1007, 1336, 1184, 1178, one after another; only the last one pays, 540), because
every declared scalar has a frame home at -O2 and the slots only line up when all of them are gone. A greedy search never starts:
one child has to carry them all.

Failed experiments:

- 28 frame and copy families on the 1007 source, pairs of the best eight children, and a lookahead of three: no child below 1007.
- `local_array_scalars` in place of `frame_array_one_element_scalar` splits the array into three locals, two of them unread, on one
  line that no declaration order can place: the chain then stops at 109.
