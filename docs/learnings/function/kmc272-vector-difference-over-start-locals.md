---
title: KMC GCC 2.7.2 -O2: a vector difference written over the locals that held the start point
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 52-instruction N64 function that copies two integer points into frame vectors as floats, takes their difference into a
third and calls a segment trace; `gcc-2.7.2-kmc` with the project's own flags (no profile change). Left at 210:
`sub.s $f4, $f0, $f4` in the target, before the end point's `swc1`, against our `sub.s $f0, $f0, $f4` after it.

The difference overwrites the local that held the start coordinate, so the result has that register:

    ax = src[0]; a[0] = ax; a[1] = 0.0f; az = src[2]; a[2] = az;
    b[0] = dst[0]; ax = b[0] - ax; b[1] = 0.0f; b[2] = dst[2];
    G = t; az = b[2] - az; d[0] = ax; d[1] = 0.0f; d[2] = az;

Scores in the app's judge: plain `d[0] = b[0] - a[0];` 515; all 720 orders of the six statements after `b[0]`, best 172;
separate locals for the differences (`dx = x - a[0]`) 260; the x half in place 305, both halves 0. From the saved best, whose
middle was a `__typeof__` block, the two halves without opening the block gave 60, and an all-families `prove_chain` of 400
variants found nothing from there. The word stored to the global is read first into a local (`t = arg0[1];`); the plain form storing it at once scored 590 to 1131, by place.

Library: decomp-repair #6525, rule `vector_difference_in_start_locals`, reaches 0 in one child from the saved best (210) and
from the plain typed form (515).
