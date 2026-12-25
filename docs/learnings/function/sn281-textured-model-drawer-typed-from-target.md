---
title: A textured-model display-list drawer (1301 instructions) typed from the target, 87352 to 0 (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-25
---

An N64 function that culls a model's box, sets a render mode, builds node matrices, loads each part's texture (4-bit, 8-bit or
16-bit, mirrored in a clamped and a wrapped form) and draws its triangles through a 32-entry vertex cache. 41 attempts had tuned
m2c's draft (a `u8 sp[320]` frame, gotos, one local per packet word) from 107012 to 87352.

Size was no obstacle. Reading the whole target once and writing it typed gave the right frame and 19706 at the first compile
(isolated app judge); the app then recorded 0. What the first version already had:

- records for the model, its parts, textures and materials, `T[i].member` at every read, `for`/`switch` for every goto;
- the published GBI texture macros (`gDPLoadTLUT_pal16`, `gDPLoadTextureTile_4b`, `gDPLoadTextureTile`), written as
  `{ Gfx *_g = gfx++; _g->w0 = ..; _g->w1 = ..; }` on one function-level cursor. The macros' arguments give all six loads;
- two arrays that nothing reads (0x40 and 0x68 bytes): the target's frame has the holes, so they are declared in frame order.

Then, each measured on the source before it:

| edit | score |
|---|---|
| texture width and height `s32`, not `u16` (27 stray `andi`); a matrix address as `base + (i * size + 0x50)` | 19706 -> 9171 (with `-mfp32`) |
| the texture index `s32` | 9171 -> 5491 |
| the index read again after its bounds test; the node index held in the function's later loop counter | 5491 -> 5266 |
| `s32` base and count in the triangle block (the count through a `(u16)` cast), a local for the cache byte, `u8` colour locals | 5266 -> 1525 |
| an empty `case 0:` below cases 1 and 2 | 1525 -> 1165 |
| `verts = m->verts; n = ..; idx = ..; base = ..; verts += base;` for `base = ..; verts = &m->verts[base]; idx = ..; n = ..;` | 1165 -> 0 |

The last source scores 10 under `-mfp64` (one float in `$f1` instead of `$f2`), so the profile alone was worth 10 here.

Undoing one edit at a time from the match: sizes 10370, base 2961, colours 485, matrix offset 360, empty case 360, cache byte
300, node counter 155, count 130, index read again 110. The texture index as `u16` is exact too.

Why the last edit works (hypothesis, from the register rows): the pointer lives across blocks and can't share the block-local
register that its array's address is loaded into, so the one-statement form loads a scratch register.

Failed: the 24 orders of the four one-statement assignments (1165 at best), and the pointer split alone (1151).

SN's preprocessor inserted null characters when these nested texture macros were expanded ("parse error at null character").
Expanding them first with another preprocessor and submitting the expanded C avoided it.

decomp-repair #5670 has the pointer split, alone and with the order, and one empty-case child per switch. One function: all
scores are measured here only.
