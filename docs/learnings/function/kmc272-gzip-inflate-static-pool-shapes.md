---
title: gzip's inflate_block, inflate_stored and huft_build under KMC GCC 2.7.2 are the published source
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Three functions of one game (169, 233 and 425 instructions) matched by writing gzip 1.2.4's `inflate.c` from its
published shape instead of tuning saved bests of 1480, 3650 and 20057. `inflate_fixed` beside them named the library.
The first compile of each scored 0, 1470 and 1570.

Shapes shared by all three:

- `register` 32-bit unsigned `b` and `k`, `NEEDBITS(n)` as `while (k < n) { b |= *inptr++ << k; k += 8; refill }` and
  `DUMPBITS(n)` as `b >>= n; k -= n;`. The steps are in place: the globals are written from the stepped locals
  (`bb = b; bk = k;`), not as `bb = b >> 2; bk = k - 2;` (630 -> 0; decomp-repair `stepped_pair_published_in_place`).
- The game's own refill is expanded in the macro: when the input pointer reaches the end of the buffer it copies
  `min(bytes left, buffer size)`. The length is set inside each arm of the `if`, not before it (1480 -> 630; family
  `local_copy_into_both_arm_heads`).

Differences from the published source:

- `inflate_stored` has no window and no flush: `*out++ = (u8) b;`.
- `while (n--)` and `while (a--)`: the target copies the old count and tests it against zero (`move $a0, $s3; ...;
  bnez $a0`). With an unsigned count GCC compares the new value with -1 instead. An `s32` count with `while (n--)`, or an
  unsigned one with `while (n-- > 0)`, gives the target (1470 -> 0 and 1570 -> 205; family `signed_postdec_counter`).
- `huft_build` is the version with `el` (the end-of-block code's length) and `lx[BMAX + 1]` with `l = lx + 1`; `v[]` is
  static. Its locals in the published order give the frame at once. An eighth `u8` parameter picks a static table pool
  instead of `malloc`: `q = (struct huft *) (pool + used);`.
- The pool's advance is the last step: `used += (z + 1) * sizeof(struct huft)` scores 205, `z * 8 + 8` 125, and the
  distance between two elements, `(u8 *) &q[z + 1] - (u8 *) q`, 0 (decomp-repair
  `pool_offset_advance_element_difference`). The original spelling is not known; only this one was exact.
