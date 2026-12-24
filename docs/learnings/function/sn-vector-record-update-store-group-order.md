---
title: a vector-record update loop matched from a typed rewrite and one store-group swap
kind: function
compiler: SN GCC 2.8.1 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 175-instruction per-frame update on an N64 game: a camera record, then ten records of 0xC8 bytes whose f64 members
group into three-member vectors 0x18 apart (position, two axes, velocity, angular velocity, three derived points).
SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32`, per function: the project default
`-mfp64` allocates odd float registers the target never uses. The m2c draft (label/goto loop, offsets on a stepped
pointer, `do {} while (0)` fences, `volatile` reads) scored 9904.

The source change, and the measured result before and after (scores, the judge used):

1. Typed rewrite: record types with a `Vec3d` per vector, one `Vec3d` temporary used for both cross products, pool
   doubles as literals, `record = &records[i]`, a `for` loop: 3122 (isolated judge, the app's).
2. `for` as `while (1) { if (i >= 10) break; ... i++; }`, since the target tests at the top and jumps back: 2202. The
   library's `counted_for_head_test_endless` offers this step.
3. The three derived points written as point at -0.9375, then point at 1.0, then point at 1.8125 (the draft's store
   order suggested the 1.0 point first): 0. Rule `member_store_triple_swap` offers it.

Failed experiments that would otherwise be repeated:

The same source under `-mfp64` scored 515; under `-O1` 9987; KMC GCC 2.7.2 `-O2`/`-O1` over 11000. Of the six orders
of the three point groups only one is exact (others 60 to 3132), and interleaving them by component is worse (2337+).
The order the target's stores appear in is not the source order.

What is controlled evidence and what is one function:

One function, verified in the app (score 0).
