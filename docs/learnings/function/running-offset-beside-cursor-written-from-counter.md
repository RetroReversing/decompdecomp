---
title: running offset beside cursor written from counter
kind: function
compiler: sn-n64-281 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

An 89-instruction N64 text-box drawing function (sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp64): a first loop takes the widest of `count` strings, a box is drawn, and a second loop draws
each string at `top + 0xA + i * step`. The target keeps the offset in a register set to 0xA in the loop's preheader,
after the `blez` guard. The saved best (780, from m2c) kept the offset as its own variable set before the loop,
walked the array with a byte cursor, and passed the offset after stepping it, which the target does not.

The source change, and the measured result before and after (scores, the judge used):

The second loop as `for (i = 0; i < count; i++) draw(.., top + 0xA + i * step, lines[i]);`: 780 -> 30 (app judge).
Parenthesising `(0xA + i * step)` is not the same (566), and a temporary for `lines[i]` costs too (905). Then the
second loop reusing the first loop's counter together with the two zero inits swapped: 30 -> 0. In a fresh typed
rewrite the first loop must be `i = 0; while (1) { if (i >= count) break; ..; i++; }` (a `for` or `while` loop
gets an entry test the target lacks, 1360). The decomp-repair rule `running_offset_from_counter` makes the first
step, and `register_name_merge+init_pair_role_swap` (`prove_chain.py --combine`) the second.

Failed experiments that would otherwise be repeated:

`y = 0xA;` before the loop with `y += step` inside, in the typed rewrite: 430. Swapping the zero inits without
merging the counters: 75. Merging the counters without the swap: 30.

What is controlled evidence and what is one function:

All of it is one function, each score measured with the app's judge (fast_judge).
