---
title: A leftover copy of a flag word and extra frame bytes from angles that fold to zero (KMC GCC 2.7.2)
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A particle triangle rotated about its first corner when `flags & 0xFFF0` is set. The target passes three integer zeros to
the rotation, but also keeps a `move $v1, $a0` of the flag word that nothing reads, and a frame 24 bytes larger than the C needs.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, then the app's own verdict:
- Literal zeros in the call: 167.
- `s16 f = p->flags; if (f & 0xFFF0) { rx = (f & 0xF0) >> 8; ry = (f & 0xF00) >> 12; rz = (f & 0xF000) >> 16; ... }` with the
  three passed to the call: 0. Each shift drops the whole field, so the values are zero; they fold late, after the copy
  and the locals' frame bytes are settled. It looks like the original's own bug: the triangle never turns.

So a dead copy of a bit field's word, with unexplained frame bytes and constant zero arguments, can be arithmetic on that word
that comes out as zero. Try it before a pad, which would also give the frame but not the copy.

Failed experiments that would otherwise be repeated:

- `s32 f` in place of `s16 f`: 167, no better than the zeros.
- The angles computed at the rotation, after an earlier call: 559.

What is controlled evidence and what is one function:

One function. Undoing the edit gives 167, and the decomp-repair rule `zero_angles_from_masked_flag_nibbles` recovers 0 from
there. The three shift counts are what fits the bytes; other counts that drop the fields were not tried.
