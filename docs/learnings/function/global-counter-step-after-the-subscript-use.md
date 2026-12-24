---
title: A counter's step belongs right after the statement that subscripts with it (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -O2 -g
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 512-instruction textured sprite drawer of an
N64 game, KMC GCC 2.7.2 `-G0 -mips3 -mgp32 -mfp32 -O2 -g`. It builds two matrices, a four-vertex quad and display-list
packets through a global cursor, and counts the matrix slot it used in a global.

The source change, and the measured result before and after (scores, the judge used), by `fast_judge.py` and then the app:
- A plain typed rewrite (packet macros, a vertex record with `v++`) replaced the machine draft (28929 -> 4011).
- The rounded texture width held in a local -> written at each use, and a `u32` width parameter (-> 2461).
- A `u16` corner parameter stored to vertex halfwords -> `s32`: the target reads it with `lhu` from its stack slot at
  each use instead of giving it a saved register (part of 1426 -> 0 with the next two placed).
- `count++` written after eight packets -> after the second packet, the one that takes `&T[count]`: the target computes
  `count + 1` right beside the element's address, although the store lands after all the packets (220 -> 0).

Failed experiments that would otherwise be repeated: `&T[count++]` in the packet itself (3296, worse than the separate
statement); `s16` instead of `u16` for the corner parameter (unchanged).

What is controlled evidence and what is one function: one function. The step's placement is decomp-repair's rule
`global_step_after_index_use`; the widening and the inlining are `narrow_widening` and `reread_temporary_inline`.
