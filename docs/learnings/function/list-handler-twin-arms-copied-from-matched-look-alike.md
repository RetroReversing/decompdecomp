---
title: A list handler's iterator arms copied from a matched look-alike (1593 -> 0)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

An 83-instruction message handler (`switch` with a jump table) that steps a global circular-list cursor forward or
back and wraps at the list head embedded in its object. SN GCC 2.8.1,
`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. The saved best was an m2c draft with numbered stack
slots and `if (0)` goto scaffolding.

The source change, and the measured result before and after (scores, the judge used):

`find_similar` listed a matched handler at 74%. Its two cursor arms (inline `list_begin`, `list_end` and `iter_dec`
over a one-pointer iterator struct) were copied unchanged; only the other arms were written from the target.
The app's judge: 1593 before, 0 at the first compile.

Failed experiments that would otherwise be repeated:

Removing the zero-length `char dummy[0];` member from the iterator struct alone: 1738.

What is controlled evidence and what is one function:

One function. The donor's types and helpers carried over to a second handler with other cases and constants.
