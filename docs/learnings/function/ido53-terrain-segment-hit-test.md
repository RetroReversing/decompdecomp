---
title: A held u16 bound needs continue, and register locals' homes decide the frame (IDO 5.3 -O2)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: observation
families: m2c_reread_member_bound_halfword_loop_for_continue, m2c_nested_halfword_frame_counters_for, m2c_centre_edges_temps_inline, m2c_shifted_counter_element_subscript, m2c_two_points_copied_one_line_each
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 710-instruction N64 segment against terrain-cell hit test: two nested `u16` cell loops whose counters live in the
frame, a clipped copy of the segment, and an inner `u16` loop over the cell's objects. The app's best stood at 11566
under its 7.1 profile. One 5.3 sign in the listing (a `u16` counter kept in the frame beside its masked copy) chose
the compiler; m2c's untouched draft scores 23530 there, and typed C reached 0.

The source change, and the measured result before and after (scores, the judge used):

fast_judge throughout, ido-5.3; the app then recorded 0.
- The inner loop's bound is a member (`k < cell->objs->count`). The target reads it again only after the calls in the
  body. `if (!(mask & e->mask)) { continue; }` gives that; the same body in a nested `if` reads it on both paths:
  3479 -> 2529 on the draft with typed locals not yet in.
- `p = &t[k]` for `p = t + (k << 5)`: the byte sum leaves a second induction variable in a saved register: 7456 -> 5685,
  and 1915 when put back into the finished C.
- Four temporaries for a box's edges (two halves, two centre fields) written at their reads: 13491 -> 7726.
- The two ends of the segment copied with x, y, z on one source line each: 40 -> 0 at the end. Joining only the second
  trio is also 0; other orders on separate lines gave 44 to 48.
- `minX = maxX = x0; minY = maxY = y0;` as chains: 20 -> 0. As four statements in another order: 45.
- A callee returning `u8`, kept in `u8` locals, for `s32` results masked with 0xFF: 220 -> 0.
- The `u16` cell index as a local, not a mask inside the subscript: 425 -> 0.
- Declaration order alone, 109 -> 0 from the repaired draft: register locals have homes too, so two `u16` ones go beside
  the `u16` counters and two `u8` ones beside the `u8` flags. Scattered between words, they made the frame 8 bytes larger.

Failed experiments that would otherwise be repeated:

- Retyping the results as `s32` with no mask: 1732.
- The library's `ido_sp_declaration_order` and `ido_sp_frame_gaps` stop at 109: they fill holes in list order, not by size
  (repair request 1798170311-1fcc).
- Two edits raise the score alone and are still needed: the inner `for` (11796 -> 13097) and one name for a float pair saved
  round a call (12953 -> 13491). A greedy search drops both.

What is controlled evidence and what is one function:

One function. The scores that end at 0 are single changes to the finished C; the rest are steps of one chain, so their
size depends on what came before. That as1 orders the segment copies by source line is a reading of the rows, not of as1.
