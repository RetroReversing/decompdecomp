---
title: IDO 5.3 -O2, a model-part segment test written from its matched siblings (0 at the second compile), with three scales kept in saved float registers across the loop
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
families: m2c_passed_matrix_translation_words, m2c_float_local_home_copies, m2c_matrix_row_squared_lengths, ido_spill_home_order
date: 2026-12-25
---

A 257-instruction N64 function: it walks a model's part table, copies each part's matrix, rescales it by its rows'
squared lengths, pushes it, calls a segment test for each active part and pops the stack by the difference of two
parts' depths. It was recorded as ido-7.1 and its best was 11565, a searched draft with dead scaffolding and gotos.

Written once from the target with the records and loop of its matched siblings (ido53-model-sphere-hit-from-draft.md):

| source | ido-5.3 | ido-7.1 |
|---|---|---|
| first compile, the reciprocals written in the call, `scaleMatrix(m, 1.0f / (sum), ..)` | 2773 | 2903 |
| each reciprocal in a float local of its own first | 0 | 130 |

What the target says about each point:

- `div.s $fv0`, `$fv1`, `$fa0` with the results moved to `$a1..$a3` afterwards are named locals; the same divisions
  written in the call (the other arm of the same `if`) go to `$ft` temporaries. The three locals also fill the frame.
- `mul.s $fs1, $fs1, $fv0` after all three sums is `sx *= scale;` as statements of their own: `sx = (sum) * scale;`
  scores 1460, and the sums with the last square first (m2c's order) 969.
- `lwc1 $fs1, 0x84($sp)` before a loop and `swc1 $fs1, 0x84($sp)` after it, with nothing setting the slot, is one float
  local set only on the first pass (`if (i == 0)`) and read on the later ones. m2c gives it two names.
- With every instruction right, the frame has a word for each local, so two were still missing: the scale read once
  and the matrix slot passed to the callee are locals too (0 with both, 33 and 19 with one or neither).

From m2c's untouched draft the decomp-repair library reaches 0 as well (16046, decomp-repair #5817), in eleven steps
that each improve. m2c wrote the matrix as thirteen separate locals; making them one array is worth 8576 of it.

One function; the scores are measured, in the isolated judge and then by the app (0).
