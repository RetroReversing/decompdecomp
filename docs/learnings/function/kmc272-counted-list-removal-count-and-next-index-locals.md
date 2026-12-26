---
title: A removal from a counted list reads the count and then the next index into locals (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-26
---

A 44-instruction function finds a word in a list, moves the tail down with `memcpy` and steps the `s16` count back (an
N64 game). The target loads the count twice at each test (`lh` for the compare, `lhu` for the move's length).

- No cached count: `for (i = 0; i < G; i++)` with `s16 i` and `G` read again in the found arm gives both loads. A count
  local set in the loop or in its test scores 1124 to 1594 (saved best, with a cached `u16` count and a `volatile` pad: 835).
- The element's address as a local before the test: 515 -> 160.
- `s32 next = i + 1;` for `count - (i + 1)`: 160 -> 65 (without it GCC writes `count - 1 - i`).
- The address as `i * 4 + B` with the base an `s32` (`addu $a0, $v0, $v1`, index first): 65 -> 60.
- `s32 n = G;` before `s32 next = i + 1;` (the count is sign-extended first): 5 with `&B[i]`, 0 with `i * 4 + B`.

decomp-repair rule `guarded_search_remove_shift_for` (835 -> 0 from the saved best, 1879 -> 0 from m2c's draft).
