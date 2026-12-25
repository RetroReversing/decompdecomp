---
title: A sphere against the triangles of a grid's tiles, rows by subscript, products after the call and every packed field masked (IDO 5.3)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-25
families: m2c_member_scale_products_after_call, m2c_slot_copy_temp_fold, m2c_spilled_row_offset_frame_counter_for, m2c_member_bound_row_element_loop_for, global_step_temp_tested_as_global, m2c_two_index_end_word_loops_nested_for, loop_nested_tail_guards_continue, m2c_float_pair_second_argument_address, m2c_three_corner_rows_of_member_table, m2c_record_pointer_frame_copy_one_name, m2c_box_reject_sums_inline, packed_word_high_field_masked, m2c_float_element_pointer_updated_in_place, ido_spill_home_order
---

A 454-instruction N64 function walks the tiles a sphere covers, each tile's parts and each part's triangles, and records a
position, a score and a packed id for every hit. As in the object query over the same grid
(`ido-o2-grid-sphere-query-cell-minimum-in-local-and-one-line-store.md`), a halfword argument narrowed through a fresh
temporary (`sll $a0, $v0, 16; sra $t7, $a0, 16; move $a0, $t7`) says `ido-5.3`: the matching C scores 3068 under `ido-7.1`.

The exact source with one thing changed at a time, all under 5.3:

| changed | score |
| --- | --- |
| nothing | 0 |
| the triangle as a sum, `(Tri *) ((s32) part->tris + l * 8)`, not `&part->tris[l]` | 2944 |
| the hit limit tested and passed under one name (below) | 2190 |
| the scaled radius computed after the cell-mask call, not before the rotation test | 1395 |
| the scaled x computed before the cell-mask call, not after it | 1174 |
| the packed id's high field without its mask, `cell << 22` for `(cell & 0x3FF) << 22` | 315 |
| the `u16` cell mask declared last, not in front of the floats | 39 |

## What to look for

- **An element, not a sum.** With the sum IDO steps a second induction variable by the row's size. The target shifts the
  counter in every pass (`sll $t8, $s1, 3; addu`), which is what the subscript gives.
- **A mask that makes no instruction.** The shift drops the bits, so `& 0x3FF` leaves no `andi`. It still uses up a temporary, and every
  `$tN` after it is one off without it. If the packed word's other fields are masked, mask this one.
- **One address, two names.** The target loads the limit through a `lui` of its own for the test and builds the same address again for
  the call. The source tests a member of a configuration record and passes the global that stands at that address. No spelling
  with one name came close (seven tried on a late draft: 2254 to 2288, where two names gave 64).

## From m2c's draft

With the limit's second name written by hand, the rules of decomp-repair #5883 and older ones take the draft 12071 -> 0 in one
`prove_chain.py` run of picked families:

- the scale member's products moved below the call: 12071 -> 9241
- slot copies folded: 7234; the parts loop, whose counter and row offset are both spilled, as a `for`: 6620; the triangle loop: 6113
- the hit count tested as the global: 4953; the two tile loops as `for`: 4573; the `continue` guards in one child: 2295
- the tile pointer under its slot's name, which first needs the member temporaries inlined (`--lookahead 40` found the pair): 2140 -> 1148
- the box tests with their sums in place: 440; the id's mask: 163
- `ido_spill_home_order` last: 49 -> 0. It stalls at 60 while m2c's score pointer and scale temporary are still declared.
