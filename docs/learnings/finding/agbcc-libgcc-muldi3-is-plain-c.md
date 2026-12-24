---
title: agbcc's libgcc __muldi3 is plain C from libgcc2.c with longlong.h's umul_ppmm
kind: finding
compiler: old_agbcc -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
A 56-instruction leaf of a GBA game: four arguments spilled to a 16-byte frame, four 16x16 `muls`, a `0x10000` carry
and `pop {r4, r5, r6, r7, pc}`, in an `old_agbcc -mthumb-interwork -O2` project. It is libgcc's `__muldi3`. The m2c
draft had lost the 64-bit types. `old_agbcc -O2` (no interwork), applied to the function alone.

The source change, and the measured result before and after (scores, the judge used):
libgcc2.c's source as it is: `long long f(long long u, long long v)`, a `DIunion` of two `s32`, `uu.ll = u; vv.ll = v;`,
`w.ll = ({ DIunion __w; umul_ppmm(__w.s.high, __w.s.low, uu.s.low, vv.s.low); __w.ll; });`, then
`w.s.high += ((u32) uu.s.low * (u32) vv.s.high + (u32) uu.s.high * (u32) vv.s.low); return w.ll;`, where `umul_ppmm` is
longlong.h's generic C form (16-bit halves in `u32` locals, `% 0x10000` and `/ 0x10000`). The app's judge: 5120 (saved
best) -> 360 under the project's flags -> 0 under `old_agbcc -O2`.

Failed experiments that would otherwise be repeated:
Writing the four products straight into `w` without the statement expression's own `DIunion` left register rows (890):
the inner union's copy to `w` is what gives the target's `r1:r0` moves before the cross products.

What is controlled evidence and what is one function:
One function. Other libgcc 64-bit routines were not tried here.
