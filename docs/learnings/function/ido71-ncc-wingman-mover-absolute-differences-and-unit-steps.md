---
title: An N64 wingman mover is C++ (`1.0f * push` stays `mul.s`), with both differences named before the test and conditional expressions for sign and absolute value
kind: function
compiler: ido-7.1-ncc -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 274-instruction N64 update of an object that follows a leader: a virtual call fills a matrix, the position is blended
towards a point on a circle, held between limits, and pushed 75 units away from the leader along one axis. The project's
default is C, `ido-7.1` with the same flags. The source is exact under both `ido-7.1-ncc` and `ido-5.3-ncc`.

The sign that it is C++: `y += 1.0f * push` in one arm and `-1.0f * push` in the other, where the target loads 1.0 and
multiplies by it. The C front end drops a literal `1.0f *` (checked on a two-line function: `add.s` alone); NCC keeps it.
As C the closest source also had the operands of `heading + table[i]` and `inverse * x` the other way round.

The source change, and the measured result before and after (scores, the judge used):

By hand, `fast_judge.py` under `ido-7.1-ncc`, from typed records and a real virtual method:

- the first draft, with every absolute difference written out: 5713; the differences in locals, the second one set in
  the `else` arm that reads it: 3997;
- both differences set before the first test (`dx = x - m[12]; dy = y - m[13]; if (ABS(dx) < 75.0f)`), and
  `push = 75.0f - ABS(dx);` in a local before the sign: 67. The target computes the second difference only in the arm
  that uses it, which is IDO's doing;
- the heading declared in the block that sets it, so that it lies below the function's own locals, and eleven of those
  (the position, the blend and its inverse, both differences, the distance, the push, the sign): 0.

From m2c's untouched draft the library gets there with no step by hand, 12665 -> 0 (`prove_chain.py` in four stages; the
C++ wrap and the virtual call, which change no score, applied first).

Failed experiments that would otherwise be repeated:

- The conditional expressions pay off only together: with `if`/`else` arms 644, the signs alone as `?:` 2823, the
  absolute values alone 644, both 4.
- As C, under `ido-7.1` and `ido-5.3` alike, the same sources scored 3404 to 4568.
- `if (px < x) { d = x - px; .. } else { d = x - px; .. }`, which the target's code shows, is not in the source: IDO
  compiles `d = x - px; if (d > 0.0f)` to that.

What is controlled evidence and what is one function:

The dropped `1.0f *` is a controlled test of the two front ends. The scores are measured on this one function.
