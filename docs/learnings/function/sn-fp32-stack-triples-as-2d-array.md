---
title: SN GCC bounding box: eight stack float triples as f32 v[8][3], -mfp32 and an unused matrix
kind: function
compiler: SN GCC (sn-n64-281)
evidence: verified
date: 2026-12-24
---

A 177-instruction function of an N64 game: eight calls, each filling three consecutive stack floats, then a min/max
loop over them. Exact under `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32`, set for this function only
(the project default is `-mfp64`, which hands out odd float registers the target never uses).

The source change, measured with the app's judge:

- the best machine draft (separate `spXX` scalars and a scratch array overlapping them): 658 under `-mfp32`;
- `f32 v[8][3];`, `&v[i][0..2]` at the calls, `for (i = 1; i < 8; i++)` over `v[i][k]`, the max tests as
  `v[i][k] > *max`, and an unused `f32 m[4][4];` declared after `v`: 0.
- Without the unused matrix the frame is 0x40 bytes short (32, stack rows only; `frame_gap_scaffold` closes it).
- With the max tests as `*max < v[i][k]` the two compare loads come out swapped.

Failed: `prove_chain.py --families all` from the machine draft under `-mfp32` stopped at 623.

One function; the array rewrite is on the repair list, since it computes indexes from the `spXX` names.
