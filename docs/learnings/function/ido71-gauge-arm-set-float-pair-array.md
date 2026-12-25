---
title: Two frame floats set in every arm are an array, and a matched sibling gives the rest (IDO 7.1 -O2)
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

An N64 HUD gauge with a scrolling number scale (265 instructions, `ido-7.1 -O2 -mips2 -G 0 -non_shared`, C; the
isolated judge gives 0 under ido-5.3 with the same flags too). It is the sibling of the gauge in
`ido71-gauge-float-pair-array-matrix-point.md`. Two floats are set in all three arms of a nested test
(`swc1` to `0x64($sp)` and `0x60($sp)`) and converted later in one call; a third float set in the same arms lives in `$f20`.

The source change, and the measured result before and after (scores, the judge used):

Saved best 5911 in the app, m2c's untouched draft 15151 in the isolated judge. Exact in the app. Written from the
sibling's matched C, the first compile was 2262. Then, isolated judge, each on top of the one before:

- `world = p->world; if (world->mode == 4)`, a local for a pointer the target loads into `$v0`: 2262 -> 2033.
- The two floats as `f32 yy[2]`: 2033 -> 3. As scalars one of them took `$f20` and the third float went to the frame.
- The number's offset in the loop as a float local of its own, not the one used above the loop: 3 -> 0. It supplies
  the frame word that was missing.

Failed experiments that would otherwise be repeated:

- `x0 = 195.0f + 5.0f;` is folded (2711 against 2262 for `x0 = 195.0f; x0 += 5.0f;`). Staging either literal in another
  local, or `x0 = x0 + 5.0f`, gives the same 2262.
- The array with its elements the other way round: 11 against 3.
- The loop's lower bound as a named local: 3, against 0 with the bound in the loop's test.

What is controlled evidence and what is one function:

One function's match; the numbers above are controlled for it only. No scaffolding. decomp-repair PR 5842 has the rules:
m2c's draft goes 15151 -> 0 with the three float constants written as literals by hand and the order of the steps chosen
by hand. On the sibling's draft, two of those rules taken alone each score slightly worse (16850 -> 16865).
