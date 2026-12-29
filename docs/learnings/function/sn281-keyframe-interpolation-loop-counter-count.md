---
title: sn281 keyframe interpolation loop counter count
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:
An N64 keyframe table interpolation (216 instructions): a sentinel count loop, two range tests, a search loop, then
six interpolated fields. `sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32`.

The source change, and the measured result before and after (scores, the judge used):
- `lo = hi = 0;` written `hi = lo = 0;`: 455 to 340.
- count in the later search loop's counter, `for (i = 0; t[i].key != 0; i++) {} n = i;`: 340 to 10
  (decomp-repair rule `count_loop_in_later_counter`).
- `p = &t[i];` written `p = (void *) ((s32) (i * sizeof(*t)) + (s32) t);` for both pointers: 10 to 0
  (rule `record_element_address_integer_sum`). The app's judge.

Failed experiments that would otherwise be repeated:
A static inline count helper, or a separate count variable copied into `n`, both stop at 110 (registers only).

What is controlled evidence and what is one function:
One function.
