---
title: A 2549-instruction quad cutter from twelve uses of one macro; its swap temporary belongs at function level (8160 -> 0)
kind: function
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

An N64 display-list preparation routine (SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32`):
three passes, one per axis, each partitioning an array of polygon pointers, then a double loop that compares bounding
boxes and cuts two overlapping quads along each other's low and high edge on both remaining axes. That makes twelve
almost equal blocks of about 180 instructions: a swap, a `while` that rotates a quad's four `u16` indices until two
vertices lie on the edge, an unaligned `lwl/lwr` record copy, a division, two interpolation calls. No draft existed.

The source change, and the measured result before and after (scores, the judge used, fast_judge = the app's judge):

Written from the target as macros with typed records: 82350 at the first compile, then

1. The two outer loops of the first pass as `i = 0; while (1) { if (!(i < n)) break; ..; i++; }` (the target ends them
   with `j top`), the other two passes as plain `for`; one pointer local for each vertex that is read and then
   passed: 58742.
2. The rotation's store order. The next loop test reads two of the four indices back, and whether it reuses the register
   (`andi $v0, $a0, 0xffff`) or reloads (`lhu $v0, 0xa($s0)`) follows from it: 58262 -> 13330.
3. The cut vertex filled in member order, x then y then z, with the cut coordinate in its own place
   (`nv.x = va->x; nv.y = a.y0 = b.y0; nv.z = va->z;`). One order explains the three schedules the axes have in the target;
   "the cut coordinate first, then the other two" fits none: 2050.
4. The rotation's temporary declared once at function level (`u16 t;`, `t = v[0]; v[0] = v[1]; v[1] = v[3]; v[3] = v[2];
   v[2] = t;`), not in the macro's block. In a block it gives way to the other loads and takes `$a0`; shared by the twelve
   sites it is allocated globally, after them, and takes `$a1`. Differing rows 147 -> 27. This step alone, undone in the
   exact source: 8160.
5. The table-full exit written out in each block (`{ o->fl |= 1; return; }`), which jump optimisation merges into the last
   one, not a `goto` to a shared label; and the quotient before the vertex pointers (`f = ..; va = ..; vb = ..;
   g = 1.0f - f;`): 480 -> 0.

Failed experiments that would otherwise be repeated:

At block scope no arrangement of the rotation was exact: about 60 orders with one or two temporaries, `u16` or `s32`, left
at least 135 differing rows (of 2549). `!(A && B)` for `A || B` and an inline function for the rotation gave the same bytes.

What is controlled evidence and what is one function:

Step 4 is controlled for this function (one declaration moved, 0 against 8160). When one block repeats with the same wrong
register each time, try its scratch variable at function level before its statement order. Rank variants of a function this
long by differing rows (a sequence match of the two listings), not by the score: here the two disagreed.
