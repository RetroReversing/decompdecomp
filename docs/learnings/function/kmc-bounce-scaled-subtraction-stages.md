---
title: Two velocity components losing a term and then a scaled part of it are computed in stages, the term scaled in place
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 117-instruction N64 function that slides a movement along a wall normal, rounds it, and bounces a second vector off
the normal. Its saved best was a searched draft with nested one-shot loops (705). A typed rewrite from the target
(`{f32 x, y, z}` parameters, two frame vectors) scored 1080 with the products written out, and differed in float
registers nearly everywhere.

The target loads each normal component once per block and keeps `n * dot` in that register. At the end it has
`mul.s $ft3, $ft3, $ft4` (the product scaled in its own register) and both results finished before the first `swc1`.

| C | score |
|---|---|
| `v->x = d.x - n->x * dot - n->x * dot * k;` and its z | 1080 |
| the products in `tx`, `tz`, shared by both blocks | 465 |
| the same, the two results in locals and stored last | 335 |
| `x = d.x - tx; z = d.z - tz; x = x - tx * k; z = z - tz * k;` | 335 |
| `x = d.x - tx; z = d.z - tz; tx *= k; tz *= k; v->x = x - tx; v->z = z - tz;` | 0 |

So the step that counts is the scaled product going back into the term's own variable. Whether the results are then stored
from locals or directly makes no difference (both 0).

Worse: `dot`, `tx`, `tz` declared again inside each block (960, or 470 with the results in locals), and the normal's
components loaded into `tx`, `tz` before the dot product (110 with the exact ending).

decomp-repair rule `scaled_subtraction_pair_in_place` (#6519) makes the exact C from the 1080, 465 and 335 forms in one child.
The app verified the linked bytes. Scores for the other rows are the isolated judge's. This is one function.
