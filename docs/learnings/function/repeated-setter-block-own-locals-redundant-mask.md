---
title: One body under two tests is an inlined setter; its locals belong to each block and its mask is still there
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 74-instruction N64 function steps a byte global up or down and, under each test, writes the same pair of globals and
makes the same two calls with `((v & 7) << K) | M` values. The saved best shared its locals between the two blocks (460).

- A `static inline` setter with two `u8` parameters and one `u16` local, `v = a; G1 = v; if (v != 0) { .. }`, called as
  `set_pair(G1, G2)` after `G2 = (G2 + d) & 7;`: 0 (the app's judge).
- The same body written out in each block with block-scoped locals: also 0.
- From the saved best three edits are needed together: locals per block, the step written on the global and read back,
  and the second value's `& 7` written again although combine drops it (its value is known to be below 8). Locals alone
  560; the mask alone 290; locals and step 330; mask and step 160; all three 0. decomp-repair rule
  `repeated_block_locals_scoped_step_read_back` (#6482).

Worse: `G1 = a; v = a;` instead of storing `v` 380; an `s32` or `u32` local 330; an `s16` prototype for the callee 600.

One function. A neighbour that is matched and takes the two globals as parameters is the sign to look for, and a mask
the target omits in one of two parallel expressions may still be in the source.
