---
title: Voice update: a loop counter the draft never set, recovered from its stepped offset (230 -> 0)
kind: function
compiler: KMC GCC 2.7.2 (gcc-2.7.2-kmc), -O2 -G0 -mips3 -mgp32 -mfp32
evidence: verified
date: 2026-12-26
---

What the function looked like: a 205-instruction N64 music-voice update looping over records of 0x1C bytes, with a counter
from -4 and a byte offset stepped beside it.

The source change, measured by the app's judge: the draft read a counter it never initialised, which is a real bug and
not a spelling. Setting it (`i = -4`) and writing the offset as `i * 0x1C` in place of a second stepped local gives
230 -> 0. The counter alone gives 450 or 130, by where it is set, so a check of only that half looks like a dead end.

In a typed rewrite of the same function the last difference was one byte member read once into a `u8` local before the
arithmetic that uses it (355 -> 0).

Lesson: before tuning a near-match, look for locals the function reads and nothing sets. The rule
`m2c_unset_counter_from_stepped_offset` proposes this one. Verified on one function.
