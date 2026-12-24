---
title: a pointer parameter copied into a local before the loop's guard (KMC GCC 2.7.2 -O2 -g)
kind: function
compiler: gcc-2.7.2-kmc
evidence: verified
date: 2026-12-24
---

A display-list texture drawer (690 instructions, `-G0 -mips3 -mgp32 -mfp32 -O2 -g`): a CI texture is loaded in strips by a
`while` loop guarded by an `if` that sets up the tiles once. Written with typed gDP macros from the matched sibling, the
judge was at 1860 under `-O2` (the profile's flags) and 100 under `-O2 -g` (20 register rows: the image pointer and the
strip height swapped, and a small constant held in a local swapped saved registers with `0xE7000000`).

The fix: `src = image;` after `left = height;` and before the `if (left > step)`, with the loop computing the texture
address from `src`. Score 0, on either side of `left = height;`.

Measured, so not to repeat: the copy directly before the `while` 520, the copy at entry 610, declaration orders of the
other locals and assigning the format local after the first packet all stayed at 100. `prove_chain.py --families all`
judged 400 of 1631 children of the 100 candidate without an improvement.

One function; the rule that placed the copy is a repair-list request against `loop_preheader_parameter_copy`, which only
places it directly before the loop.
