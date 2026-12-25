---
title: Two floats kept over calls are an array, and a matrix point is worked out before its scales are copied (IDO 7.1 -O2)
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

An N64 airspeed gauge (291 instructions, `ido-7.1 -O2 -mips2 -G 0 -non_shared`, C; the isolated judge gives 0 under
ido-5.3 with the same flags too). It copies a 4x4 matrix into the frame, draws a bar whose texture coordinates are
floats set before two calls (`swc1` to two neighbouring words, `lwc1` and `mul.s` after the calls), places a sprite at
`k * scale + translation`, and draws the numbers of a scale in a loop (`trunc.w.s`, `add.s`, a float division).

The source change, and the measured result before and after (scores, the judge used):

Saved best 5371 in the app, 5391 in the isolated judge; m2c's untouched draft 16850. Exact in the app. Single steps, isolated judge, each from the
draft with the steps before it:

- The two texture floats as `f32 t[2]` instead of two scalars: 9993 -> 3504. uopt substitutes a scalar's expression
  past the calls and computes it again; an element stays in the frame and is loaded.
- Both coordinates written straight from the matrix (`x = 41.0f * m.m00 + m.m30 - 8.0f;`) and the scales copied to
  locals after them: 3504 -> 2379. With the copies first, uopt reads the copies.
- The matrix as a struct of named floats, not `f32 m[16]`: 2589 -> 2108. A sum's operands then load in written order.
- The frame buffer passed as itself with a pointer prototype, no `(s32) &buf`: 2108 -> 107. The cast's address and
  the plain one are two values to uopt.
- A literal plus a product inside a call argument, with the product staged in a float local: 107 -> 92.
- The bar drawer declared `void` instead of returning an unknown word: 45 -> 0. A callee with a result reserves `$v0`.
- `1.0f * 0.125f` and `9.0f * 0.125f`, which the target multiplies at run time, come from two float locals.

Undone alone near the end (base 45): the flag set in the else arm rather than before the test 1410, the byte global
kept in a local across a call 148, the `for` as a do-while 105, the matrix as an array 550, the buffer cast 2048.

Failed experiments that would otherwise be repeated:

- Setting the two literal locals directly before the call that uses them: 1824 against 734 with them set before the two
  calls ahead of it (each after the same later steps).
- Taking the frame order with the lowest score before the text buffer is sized: it ends at 3. An order that scores
  worse at that moment (734 against 716) ends at 0 once the buffer fills its slot.
- An unfolded product of literals is also a sign of `-ncc`; here the exact source wrapped as C++ scores 6270.

What is controlled evidence and what is one function:

One function's match. The leave-one-out numbers above are controlled for it only. One thing is scaffolding: the target
keeps an empty test of the game mode (`bne; nop; b; nop`), which the match writes as an `if` with a dead store in each
arm; what the source had there is unknown. The rules are in decomp-repair PR 5839: 16850 -> 695 from the draft; the
float literals and the dead arms are by hand, and one more rule then gives 0.
