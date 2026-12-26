---
title: Float registers one round off between a vector's old components and a later delta: one local holds both, all components at once
kind: finding
compiler: SN GCC 2.8.1 (sn-n64-281) -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: two functions of one N64 game. In a
264-instruction trail update the target loads an object's old x, y, z into three registers, subtracts them from the new
position, and later computes a scaled offset in the same three registers. In a 232-instruction beam drawer the target
keeps two components of each point it transforms in saved registers and then the two differences in them. The saved
bests (350 and 731) had a local for each value, so the registers differed in every row that touched them.

The source change, and the measured result before and after (scores, the app's isolated judge; the final sources are the
app's matches):

- Trail update: `ox = (pos.x - offset.x) * scale;` and the same for `oy` and `oz`, where `ox` held the old `pos.x`. Undone in
  the exact source, a local of its own for x costs 60, y 70, z 70, x and y 80, x and z 55, y and z 70, all three 60. No single
  merge or pair gets there, so a greedy search sees no gain.
- Beam drawer: `x = a->x; y = a->y; z = a->z;` before each point's three sums, and `x = x1 - x0; y = y1 - y0;` after both. From
  the best: the components alone 1326, the fence round the first difference opened alone 1216, both 161, with the differences
  in `x` and `y` 15, with `x *= inv; y *= inv; x *= arg2; y *= arg2;` for `(x * inv) * arg2` 0.

Two more shapes from the same session, each measured the same way:

- One call result set at the top of three sibling `if` blocks (`dl = f(..); g = dl; if (dl == NULL) return;`): `dl` declared in
  each block and `g` at function level 0, both at function level 115, both in the blocks 1046. Allocation priority is
  references over live length, and one pair for all three arms outranks the pointer that lives across them.
- One allocation carved into a header, a two-pointer record and a buffer, where the target steps one register through all
  three: a byte cursor that is the call's result, the base in its own local and the null store in the `else` (755 -> 0; the cursor
  alone 400, the arms alone 1490).

What is controlled evidence and what is one function: each number is one edit put back into the exact source, or added to
the best, in one function. The register priorities were reasoned from the rows, not read from a dump.

Library: decomp-repair rule `allocated_block_pair_carved_by_one_cursor` (#6624). The others need liveness or regrouping and
are on the repair list (1798258862-2af7, 1798258863-2463, 1798258863-1700).
