---
title: A counter started before the bound test in an append-if-absent leaf (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 34-instruction N64 leaf that appends a word to
a list of at most 30 unless it is there, with an `s16` count, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2`. The target
copies the parameter to `$a1`, sets the counter (`move $a0, $zero`) in the slot of the first bound test's `beqz`, and
has an 8-byte frame. The saved best (820) imitated these with `val = arg0`, a `volatile` pad and a cached count.

The source change, and the measured result before and after (scores, the judge used), all in the app's judge:
`s16 i = 0;` before `if (G < 0x1E)`, `for (; i < G; i++)`, `A[G] = v; G++;`, and none of the three imitations: 0. The
parameter copy and the frame come by themselves.

Failed experiments that would otherwise be repeated: `for (i = 0; ..)` inside the test with `A[G++] = v` 1840, and inside
the test in an inlined helper with `A[G] = v; G++` 325; with the counter right, the append written `*(s32 *)(G * 4 + A)`
845, and `G += 1` or `G = G + 1` for `G++` 230.

What is controlled evidence and what is one function: the scores are one function's. decomp-repair rule
`append_if_absent_counter_before_bound_test` (#6545) takes the saved best and m2c's draft to 0 in one child.
