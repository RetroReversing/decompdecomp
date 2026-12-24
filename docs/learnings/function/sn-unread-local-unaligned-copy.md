---
title: An unread local initialized from a byte-aligned global makes an lwl/lwr copy and 8 bytes of frame
kind: function
compiler: SN64 GCC 2.8.1 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 338-instruction menu setup in an N64 game: a clearing loop, a few calls with long constant argument lists, a flag
store. The target copies eight bytes of a global to `$sp` with `lwl`/`lwr` (0x0, 0x3, 0x4, 0x7) and `swl`/`swr`, and
nothing reads the copy. The draft had no trace of it and its frame was 8 bytes too small.

The source change, and the measured result before and after (scores, the judge used):

Declare the local first: `struct { char c[8]; } name = <the global>;` and never read it. On otherwise exact C the judge
went 1460 -> 0. On the searched draft it went 1000 -> 16, and dropping the draft's `{ long long phantom_wide = x; }`
gave 0 (decomp-repair `unread_unaligned_local_initializer`, then `phantom_wide_drop`).

Failed experiments that would otherwise be repeated:

Another worker's rewrite without the local scored 1226 (frame 0x80 against 0x88).

What is controlled evidence and what is one function:

One function. The scores are the app's judge on the function's own profile.
