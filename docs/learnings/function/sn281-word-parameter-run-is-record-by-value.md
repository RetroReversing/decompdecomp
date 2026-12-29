---
title: SN GCC 2.8.1 words copied to the outgoing area in fours are one record passed by value
kind: function
compiler: SN GCC 2.8.1
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:
A recursive hit test whose saved best had ten `volatile s32` parameters. sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64.

The source change, and the measured result before and after (scores, the judge used):
The ten words are one 40-byte record passed by value (first two words are the x/y offsets): 3425 -> 0 at the first compile (app judge). Repair request 1798568594-1447.

Failed experiments that would otherwise be repeated:
Ten plain `s32` parameters (5680, six saved registers); the volatile form stops at 3192 with all library families.

What is controlled evidence and what is one function:
One function.
