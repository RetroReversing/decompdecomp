---
title: a look-alike whose colour comes as four byte parameters instead of a global record
kind: finding
compiler: KMC GCC 2.7.2
evidence: observation
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: `-G0 -mips3 -mgp32 -mfp32 -O2`. Two neighbouring functions of 624 and
627 instructions with one body. The first takes `u8 alpha` as its sixth parameter and reads r, g and b from a record a global points to; the
second takes three words first and then `u8 r, g, b, alpha`, and tests `if (blend || alpha != 0xFF)` where the first tests `if (blend)`.

The source change, and the measured result before and after (scores, the app's judge): from the first one's C, 4045 as it is, 3851 with the fit
before this step; 570 with the parameters in the target's order and the members as parameters (`app/twin_params.py`), 0 after the condition.
- Which parameter is which is voted by the paired stores, tests and arguments. The colour word was in no pair: its two sides nest their ors
  differently (`a | ((r | g) | b)` against `((r | g) | b) | a`), so packed words are compared field by field.
- KMC GCC computes `blend || alpha != 0xFF` without a branch, as `(blend != 0) | ((alpha ^ 0xFF) != 0)`. Written back as `||` it is exact.

Failed experiments that would otherwise be repeated:
- Putting the whole list before "one parameter more" on a tie: another function went to 575 instead of 265, with the right five parameters in
  both. The list is now taken only where it is closer.

What is controlled evidence and what is one function: the match is one function; how often the step fires and helps on others is in the pull
request.
