---
title: A tail after a ladder whose last arm returns, copied into each arm with its own locals, then the summed component stored late
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function looked like and the exact compiler and flags: a camera hand-over of one N64 game, 281 instructions
(flags above). `if (a) { A } else if (b) { B } else { return; } TAIL`, where TAIL turns a local offset by a row matrix
(`mul.s`, `add.s`), adds a position, stores the difference to another position in a global record and copies the vector.
The target holds TAIL once. What differed was registers (`$f3`, `$f4`, `$f5` rotated) and the place of the second
delta's `swc1` against the third one's `sub.s`.

The source change, and the measured result (isolated judge, then the app's match at 0):

| Source | score |
|---|---|
| TAIL once after the ladder (the saved best, literals in) | 140 |
| TAIL in both arms, on the function's own locals | 570 |
| TAIL in both arms, the two factors and the matrix pointer declared in each arm | 130 |
| the same, and `t = r.z + p->z; ..; dz = t - c->z; d->y = ny; r.z = t; c->pos = r; d->z = dz;` | 0 |
| that component order with TAIL once | 75 at best |
| that component order in both arms, the function's own locals | 145 |

Why: jump2 merges the two copies after register allocation, so the target shows one. Before that each copy is a block of
its own, and a local declared in the arm is a pseudo of one block that local-alloc places; shared between the arms it is
a global one. A neighbouring matched function of the same file had the component order.

The arms may keep `step = 190.0f; direction = 1;` and use them in the copied tail, or have the values written in: both
are 0, but the second needs the second arm's `do { } while (0)` opened as well (60 with it).

What is controlled evidence and what is one function: one function; each row was measured by putting that one thing back.
The allocation reasoning is read from GCC's public source and the scores, not traced in SN's build. In isolation the
copies look like a loss (570), so try them with the locals private.

Library: `returning_ladder_offset_transform_tail_into_arms`, then `added_offset_component_stored_before_record_copy`
(decomp-repair #6600), reach it from the saved best with its raw constant reads as literals.
