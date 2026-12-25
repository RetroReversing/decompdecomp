---
title: A segment's differences are set before the test that finds it empty, and a packed id masks every field (IDO 5.3 -O2)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
families: m2c_tested_differences_named_before_test, m2c_frame_halfwords_compared_plain, m2c_empty_arms_goto_tail_continue, packed_word_high_field_masked, m2c_quotient_start_end_chain
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 788-instruction N64 cast of a segment against the triangles of a terrain grid: clip to the grid, find the cell range,
loop over cells, then a cell's triangle groups and their triangles, and record each hit. Frame 0x188, `$f20..$f30` saved.
The app's best stood at 29687 under its 7.1 profile (29658 under 5.3); m2c's untouched draft scores 38105 under 5.3. A
matched sibling (the same cast against placed objects) gave the types.

The source change, and the measured result before and after (scores, the isolated judge, ido-5.3):

Typed C written from the target: 2896 at the first compile (7003 under 7.1). Then:
- Four frame words where the source has locals, halfword compares written with the operands the other way round
  (`lhu` loads the second operand first), and `maxY` set before `minY` in the arm that overrides both: 2277.
- `lenX = x1 - x0; lenY = y1 - y0; lenZ = z1 - z0;` set before `if (x0 == x1 && ..)` and tested as `lenX == 0.0f`: 999.
  uopt folds the first difference's test to a compare of the ends, but the other two keep their `sub.s`.
- The place of a `u16` and an `s32` register local in the declarations: 970.
- The packed id's top field masked, `((cell & 0x3FF) << 22) | ..`: the mask makes no instruction (the shift drops those
  bits) but takes a temporary, which moves every later `$t` register: 0.

m2c's untouched draft reaches 0 by library steps alone, 38105 -> 1690 in one run and -> 0 in a second. The largest steps:
the clipped parameters' saved copies (38105 -> 22170, two rules), the pool constants as literals (18873 -> 15707) and the
early exits as `continue` (1690 -> 0).

Failed experiments that would otherwise be repeated:

- At 970, fifteen spellings of the hit count, the edge flags and the found tests changed nothing.
- The differences written inside the test: all three fold (2277). Two edge-flag locals for one: 1465.
- The masked low field as `(u16) (tri & 0xFFF)`: 390.

What is controlled evidence and what is one function:

Put back into the finished C one at a time: halfword compares in m2c's order 2 to 6, `a = b = (s32) (..)` with the two
names exchanged 45, the count through a temporary 1037, signed halfword slots with casts 600. The other steps belong to
one chain, so their size depends on what came before. That the unused mask takes a temporary is read from the register
rows, not from ugen.
