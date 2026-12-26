---
title: Float rows of a function that fills several vectors of one record follow the order of the component statements, one vector at a time
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: five functions of one N64 game that compute
points, boxes and directions into a record's vectors. The scheduler interleaves the stores of different vectors (they
cannot alias), so a draft written in the target's order has them scattered, with a float local for each value and some
members `volatile` to force the reloads. The rows left are float registers and load, store and arithmetic order.

The source change, and the measured result before and after (scores, the isolated judge; each final source is the app's match):

| Function | saved best | the change | score |
|---|---|---|---|
| sweep set-up, 123 instructions | 2075 | boxes as min.xyz, max.xyz (interleaved min.x, max.x 2560, only the second box interleaved 480), then the difference vector, `sqrtf` for a wrong `fabsf` | 0 |
| its sibling, 109 instructions (`-ffast-math`) | 3805 | the same record, but min.x, max.x, min.y, max.y ..; every local read back as the member it was stored to | 0 |
| step-and-sweep test, 194 instructions | 1925 | motion.xyz, then direction.x = motion.x and so on, in two blocks (a chain a component, `d.x = m.x = E;`, 1255; direction first 60 off a block) | 0 |
| camera set-up, 155 instructions | 1270 | a matrix row times a scale with the row's translation term after it, then the next row; no `volatile`, members read in place | 0 |
| effect bounce, 214 instructions | 685 | a rotation through one `x, y, z` that holds the input and the result (separate result locals 720), then position.xyz, velocity.xyz | 0 |

Why (the compiler pass, or the register or scheduler rule), if you know it: cse shares a member's value until a store
that may alias it, and the scheduler moves loads and products over stores to other offsets of the same base, so the
target's order is not the source's. The two box orders differ between two sibling functions, so try both. Not traced
to a pass beyond that.

What is checked in for it (the decomp-repair rule or module): `paired_vector_chain_one_vector_first` for the third row
(RetroReversing/decomp-repair#6692). Gathering scattered component stores and reading stored locals back as members are
on the repair list.

Failed experiments, so nobody repeats them: dropping `volatile` alone made the camera set-up worse (3055), and so did the
rows alone (2560); regrouping only the rotation block of the effect bounce gave 910. The parts pay off together.
