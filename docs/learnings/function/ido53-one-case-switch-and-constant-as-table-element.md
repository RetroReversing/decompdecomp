---
title: IDO 5.3 -O2: a state test written as a one-case switch, and a degree factor read as element 0 of an extern array
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A camera update in an N64 flight game (`aero-fighters-assaul` `func_8028FC18`). The profile changed from `ido-7.1` to
`ido-5.3`. Judge scores of the last steps, 8857 (saved best) to 0:

- `nx += (target - camera) * 0.02` instead of `nx = camera + ...`: 1167 to 1038.
- The test for state 4 as a `switch` with one `case` instead of an `if`: 1038 to 570.
- The frame array's index in a local `s32 i`: 570 to 510.
- `extern f32 K[]; angles.v[i] * K[0]` for the degree-to-radian factor: 510 to 0. The array element is loaded before the
  frame element (`lwc1` order). A scalar `extern f32 K` gives 80, every literal spelling 510, `(0, K)` 536.

The factor is a constant in `.rodata`, so `K[0]` describes the bytes rather than a known original spelling. One function.
