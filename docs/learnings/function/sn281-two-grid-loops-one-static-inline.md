---
title: sn281 two grid loops from one static inline, and the first call args in locals
kind: function
compiler: sn-n64-281
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags: a 176-instruction text-grid flush, `sn-n64-281 -G0 -mips3 -O2 -mfp64`: an overlay copy loop, then two near-identical nested loops (full-res and half-res grid) calling through a function pointer.

The source change, and the measured result before and after (scores, the judge used): app judge, saved m2c draft 4532. One `static inline drawCells(buf, cols, rows, cellW, cellH, mode)` called twice, the second with `gridCols / 2, gridRows / 2` and mode 1; inside it `if (mode) { cellW *= 2; cellH *= 2; }` (the parameter doubled inside keeps it in a caller-saved register around the call, a doubled argument at the call is spilled: 2662 -> 645). `x = originX;` before `flag = 0;` (310), copy setup `w = cols + 1; src = ...; h = rows - 8; dst = base + w * h;` (30), and the first call's arguments read into locals `b1, r1, w1, h1, c1` in that order (0): only the order of three `lui` registers depended on it.

Failed experiments that would otherwise be repeated: the two loops written out (2663); a macro with block locals (11000+); an inline row helper with the outer loops written out (3417); passing the doubled sizes as arguments (2662).

What is controlled evidence and what is one function: one function.
