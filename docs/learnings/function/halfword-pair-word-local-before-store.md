---
title: Keyframe reader: a word from two halfwords through a local, and a real `for` (425 -> 0)
kind: function
compiler: KMC GCC 2.7.2 (gcc-2.7.2-kmc), -O2 -G0 -mips3 -mgp32 -mfp32
evidence: verified
date: 2026-12-26
---

What the function looked like: a 325-instruction N64 keyframe command reader. It joins two halfwords of a command into a
word, `(d1 << 16) + d2`, stores it through an indexed record, and loops over an unsigned count.

The source change, measured by the app's judge:

- The joined word goes into a local before the indexed store: 425 -> 100. In one statement the typed rewrite is at 525,
  because the store's address is then computed before the value.
- `if (n != 0) { for (k = 0; ; ) { ..; k++; if (k >= n) break; } }` written as `for (k = 0; k < n; k++)`: 100 -> 20. The
  hand-written guard leaves its branch's delay slot empty; the copied entry test fills it with the counter's clear.
- An unread `volatile u64` pad dropped: 20 -> 0. It stood in for 8 frame bytes the `for` brings by itself.

Lesson: a frame pad found by a search can stand in for a loop shape; try the real loop and drop the pad together. The
rules `halfword_pair_word_local_before_store` and `guarded_endless_for_bottom_break` propose these. Verified on one function.
