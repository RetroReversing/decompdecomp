---
title: One float local reused for two values changes the frame and the registers (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 170-instruction N64 function that finds the closest point of a segment, clamps the offset to a radius and records
a hit, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g`. Symptom: the frame 8 bytes larger than the target's with one
more `sdc1` saved register, the dot product's multiplies issued early, or (frame right) one float in the wrong
register throughout.

The source change, and the measured result before and after (scores, the judge used):

With one local per value (dot, lenSq, t, len, scale, dist) the app's judge gave 1045 to 2094. Three locals each
holding two values with disjoint lives was exact (0): the dot product's local also takes the clamp scale, the squared
length's also takes the length the callee returns, and the quotient `dot / lenSq` shares one with `len - radius`.

Failed experiments that would otherwise be repeated:

Merging only two of the three pairs stayed at 125 to 500. `static __inline__` vector helpers did not replace the
reuse. Declaration order of the three locals moved the same source between 0 and 504.

What is controlled evidence and what is one function:

One function. That a second assignment to a local changes how sched1 orders its first computation is a reading of
the output, not traced in the compiler's source.
