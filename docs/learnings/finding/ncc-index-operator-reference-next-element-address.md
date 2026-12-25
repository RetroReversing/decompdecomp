---
title: IDO 5.3 C++ takes the next vector of an array by an address of its own when operator[] returns a reference
kind: finding
compiler: IDO 5.3 NCC -O2 -mips2 -non_shared -Xcpluscomm
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 781-instruction N64 function that draws a trail of particles: a loop over the points, a `switch` on a mode, vectors of
three floats in the frame, colours blended between two ends. `ido-5.3-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm
-Wab,-r4300_mul -woff 649,838,712`. Signs in the target:

- the vector after the one just read goes through an address of its own: `lwc1 $ft0, 0x4($v0)`, then
  `addiu $a0, $v0, 0xC`, then `lwc1 $ft2, 0x4($a0)`. C subscripts give `lwc1 $ft2, 0x10($v0)`;
- a separate rodata word for each use of the same float literal, as the other C++ functions of the game have;
- components of frame vectors kept in registers beside their `swc1`, dead stores included.

The source change, and the measured result before and after (scores, the judge used):

Exact, 0 by the app's judge, from a saved best of 23371. The vector is a record with an inline member
`f32 &operator[](s32 i) { return v[i]; }`, and the arrays of points are read as `rows[i][1]` and `rows[i + 1][1]`.
Steps under the same profile (local judge):

- m2c's frame floats written as such vectors: 47388 -> 27806 in one step.
- One local for the scale factor that three blocks each set again and multiply three components by, where the draft had
  a local per block: 12490 -> 150. As three locals they are three live ranges, uopt runs short of registers and hoists a
  literal out of the loop.
- The three `h[k] = a[k] * -0.6f;` stores on ONE source line: 2 -> 0. On three lines one spill store lands elsewhere:
  as1 schedules by line.
- m2c's nine neighbouring halfwords of a triangle as `s16 vtx[3][3]`: 20 -> 2. An array has a word-aligned home, nine
  scalars sit two bytes too high.
- The local that limits a blend weight used for the unclamped product too (`w = 3.0f * r; if (w > 1.0f) { w = 1.0f; }`),
  then the frame's locals in the target's order: 105 -> 103 -> 0.

The rules are in decomp-repair #6021; `cpp_frame_floats_reference_vectors` starts them.

Failed experiments that would otherwise be repeated:

- The exact source under `ido-7.1-ncc`: 2785. IDO 5.3's C front end does not compile it.
- Vectors as plain `f32 v[3]`, or left as scalars: the values are reloaded from the frame.
- `cpp_frame_floats_reference_vectors` on two C++ functions of the same game without the `addiu`/`lwc1` sign: 5609 -> 6661
  and 8274 -> 8454. The sign is needed; C++ alone is not enough.
- A greedy search: six of the steps on the way score the same or worse alone, and it stops at 22746.

What is controlled evidence and what is one function:

All of it is one function, matched exactly. The single line is controlled in an otherwise exact source (2 against 0) and
the shared factor in a near one (12490 against 150, nothing else changed); the reference sign is supported by the exact match and by the two functions
that got worse without it, not by a snippet.
