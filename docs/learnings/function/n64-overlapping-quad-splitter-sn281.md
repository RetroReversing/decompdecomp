---
title: A 2549-instruction overlapping-quad splitter, exact from one block template and one function-level swap variable (SN GCC 2.8.1)
kind: function
compiler: sn-n64-281 (SN GCC 2.8.1) -G0 -mips3 -O2 -mgas -meb -mhard-float -mfp32
evidence: verified
date: 2026-12-26
---

What it looked like: a routine of an N64 racing game that had been set aside as assembly. It sorts quads of one of three
axis-aligned kinds to the front of a pointer array, takes every overlapping pair and splits one quad along each edge of the
other: three loops with four near-identical clip blocks each, `lwl`/`lwr` record copies, `c.eq.s` loops, `div.s`, and
constants in `$f24`. It has three small neighbours (a sort callback, a bounding box, a vertex blend). Only even float
registers: `-mfp32` for all four, the `-mfp64` profile of the region leaves `$f1` for `$f2` everywhere.

The source change, and the measured result (fast_judge.py, then applied in the app, which records 0): written once from the
target by a script that emits the twelve blocks from one template, so each fix below went into all of them at once.

- First typed compile: 79790. The two vertices of an edge in pointer locals (`p = &m->verts[f->v[0]]; q = ...;`), not the
  subscript written at each use: 58132. After a store through a record GCC reloads the vertex base for a repeated subscript.
- The new vertex filled in x, y, z order in every block, whichever component is the cut (`v.x = p->x; v.y = a.y0 = b.y0;
  v.z = p->z;`), after the fraction and both pointers. The wrong order in one block alone scores 690.
- The complement as a local beside the fraction (`u = 1.0f - t;`), not `1.0f - t` in the two calls: the loop pass hoists
  invariants in the order it meets them, and the target has the constant before `addiu $s4, $sp, 0x60`. 1080 -> 0
  (decomp-repair rule `complement_argument_pair_own_local`).
- The four-way rotation `s = v[0]; v[0] = v[1]; v[1] = v[3]; v[3] = v[2]; v[2] = s;` with `s` declared once for the whole
  function. In a block of its own (twelve locals) it scores 8160: register rows, and the second test of the loop reloads
  its halfword instead of taking it from the register. The library's `block_local_function_scope` makes this step alone
  (8160 -> 0).
- The first pair of nested loops tests at the top and jumps back (`while (1) { if (!(i < n - 1)) break; ... }`); written as
  `for` loops like the other two pairs it scores 3125.

Failed experiments that would otherwise be repeated: with the rotation's temporaries local to the block, all 1088 orders of
four reads and four stores stop at the same best, and so do seven spellings of the loop around it (`while` with `||` or a
negated `&&`, `for (;;)` with a `break`, a guarded `do`, ...: the first four and the guarded `do` compile identically). When
no order or spelling moves the rows, change the variable's scope.

What is controlled evidence and what is one function: each step above except the first two was undone on the exact source and
judged again. All of it is this one function.
