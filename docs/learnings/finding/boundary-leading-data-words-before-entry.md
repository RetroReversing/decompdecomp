---
title: an extent can start on stray data words before the real entry
kind: finding
compiler: sn-n64-281
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

An N64 game, `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. A 12-word extent began with
`xori $a0,$zero,0x6C69` and `ldr $a1,0x800($s3)`: the bytes are string-like data between the previous function's
`jr ra` delay slot and the real body. `ldr` is never emitted for this 32-bit code and `$s3` is undefined there. The
boundary evidence reported no warning; saved bests of 690 to 1200 came from writing C for the whole extent.

The source change, and the measured result before and after (scores, the judge used):

`propose_change` with `trim_start` (end = the real entry, 8 bytes later), applied with no claim held on the function.
The remaining 10 words were the same body as the matched function that follows, with one other constant: exact at the
first compile with the app's judge.

Failed experiments that would otherwise be repeated:

Unions, volatile arguments, goto forms and other compilers against the untrimmed extent cannot reach 0.

What is controlled evidence and what is one function:

One function.
