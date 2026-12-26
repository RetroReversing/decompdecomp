---
title: A rotated sprite quad: address-taken corner locals and inline helpers, not a point array (SN GCC 2.7.2)
kind: function
compiler: sn-n64-272-0006 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

An N64 display-list builder of 480 instructions in one basic block: it turns a sprite's four corners by a sine and cosine
(sixteen `mult`), writes four vertices, then about 24 commands through a global cursor. The target releases its frame
before `jr $ra; nop`, so it is SN GCC, not the project's KMC profile. The two matched functions just before it in the
file (a point rotation taking two `s32 *`, and a one-vertex writer) have no `jal` here: they are inlined.

The source change, `fast_judge.py` scores, then exact in the app:

- a typed rewrite with an array of points, function-wide `x` and `y`, and the vertex writer as a macro with locals: 9724
- the vertex address `&V[frame * 16 + n]` as base plus two terms, and `x`, `y` local to each rotation: 6665
- the corners as eight `s32` locals (`x0, y0, .. x3, y3`), each pair passed by address to a static inline rotate
  helper copied from the matched neighbour: 2510
- the last vertex address with the running index next to the base, `&V[n] + frame * 16` (the target loads `n` first): 2470
- `v->x = o->x + dx + viewX;` for `v->x = viewX + (o->x + dx);`, the `y` store unchanged: 0. It decides which of two
  local values gets `$a1`, and with it nearly every register row after.

Failed experiments that would otherwise be repeated:

- the corners as plain locals whose address is not taken: 30692 (they live in registers, the frame is gone)
- the inline rotate helper over the point array: 6665, the same as without it; an inline vertex writer over the array: 9719
- `viewX + o->x + dx`: 7521; `D * 16 + (u32) &V[frame * 16]`: 3430; the operands of the inner sum swapped: unchanged
- fourteen single edits at 2470 (declaration order, the helper bodies' temporaries, the operand and grouping order of the
  sums): one exact, eight unchanged, five worse

One function's match. The array rewrite is decomp-repair's `rotated_corner_array_to_address_scalars` (it pays off from
the source without search scaffolding: 14281 -> 6476), and `commute_factor` finds the last step by itself.
