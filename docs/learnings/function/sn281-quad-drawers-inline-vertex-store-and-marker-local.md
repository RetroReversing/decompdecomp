---
title: Quad drawers of one engine from the matched sibling's macros: inline vertex stores, by-value colours lerped by the byte, a marker local
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags: three display-list functions of one N64 game,
all saved in the tens of thousands from m2c drafts that no edit improved: a textured quad in the world (419 instructions,
25471), a triangle batch with cached render state (569, 21845) and a clipped screen quad (1031, 71084). A matched
neighbour (a line batch of the same file) already had the engine's `SET_BLEND` macro, the vertex record and the
`gSPModifyVertex` triple. Judged by the app: 0 for all three.

The source change, and the measured result before and after (scores, the judge used), each written once from the target
with the neighbour's types and macros:

- World quad: the four vertices as `static inline void setVtx(PolyVtx *v, f32 x, f32 y, f32 z, f32 s, f32 t, u32 color)`
  called with `vtx + n`, the texture scale `s * (f32)(W << 6)` inside the helper. The tell is a row of `lwc1`/`add.s` for x, y
  and z ahead of the record's first `sh`, and a fresh `addiu $aN, $v0, 0x10 * n` for each record. 0 at the second compile.
  The clip test is `(d < 0 ? -d : d) > K`: GCC compares in each arm, so the listing has two loads of two equal pool words.
- Clipped quad: four `u32` colour parameters edited in place through `ColorBytes *p0 = (ColorBytes *)&c0;` (dead `lw` of
  the stack arguments at the top of the listing are that address being taken), and `dst->r = src->r + (dst->r - src->r) * t`
  for r, g, b, then a. The `c.le.s` with 2147483648.0f, `sub.s`, `trunc.w.s`, `or` runs (32 of them) are plain float-to-`u8`
  stores: never write them out. The three `gSPModifyVertex` packets a corner are one inline helper. 0 at the first compile.
- Triangle batch: a state chosen as `tex = 0xE; if (c) { tex = 0xF; }` and tested again as `tex == 0xE` gave 280 where the
  target has `addu $a3, $a1, $zero` and `bne $a1, $a3`: the constant is a local of its own (`on = 0xE; tex = on; ... tex == on`),
  and the cache test names `tex` first (`tex != cached`). decomp-repair rule `overridden_default_marker_local` (#8359).

Failed experiments that would otherwise be repeated:

- World quad: the nine stores in place through a stepped pointer 13051; the helper given the already scaled s and t 3341.
- Triangle batch: `tex = c ? 0xE : 0xF` 770; `setCombineMode(c ? 5 : 4)` instead of a call in each arm 2862 (it also keeps
  the state record's address in a saved register across the call).

What is controlled evidence and what is one function: the scores above are each one change from the exact source, except the
2862 and 770 steps, which still held the later ones. That engine's other games were not compiled.
