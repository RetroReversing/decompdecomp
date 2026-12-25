---
title: Three stepped pointers for one {x, y, z} grid - give y and z a comma-constant base (IDO 5.3)
kind: function
compiler: IDO 5.3 -O2 -mips2
evidence: verified
date: 2026-12-25
---

`drawShockwaveRing` (aero-fighters-assaul, 570 instructions, `-O2 -mips2 -G 0 -non_shared -Xcpluscomm
-Wab,-r4300_mul`). A nested loop fills three rings of ten `{f32 x, y, z}` records in the frame from two tables
(`mul.s` by the row's scale, then by 50), copies element 0 to the end of each ring, and draws four quads per segment.
The inner loop is unrolled by four. The target steps **three** pointers a word apart (`addiu $ra, $sp, 0xb8`,
`addiu $s1, $sp, 0xbc`, `addiu $a3, $sp, 0xc0`), one per component. m2c's draft did not compile; the saved best was
34609 under IDO 7.1, and the function is IDO 5.3.

What it took, isolated judge, IDO 5.3:

| C | score |
|---|---|
| typed records and `for` loops, `pts[i][j].x / .y / .z` | 13781 |
| scale first in the products, row products in locals | 10336 |
| y and z stored through `(f32 *)pts + k`, `k` a local | 5441 |
| the row products `r`, `h` named before the inner loop | 882 |
| no local for the zero index (the frame) | 650 |
| the extern constant first in `mul.s` | 205 |
| y and z bases as `(f32 *)pts + (0, 1)` and `(0, 2)` | 0 |

```c
pts[i][j].x = r * tableA[j] * 50.0f;
((Vec3 (*)[10])((f32 *)pts + (0, 1)))[i][j].x = r * tableB[j] * 50.0f;
((Vec3 (*)[10])((f32 *)pts + (0, 2)))[i][j].x = h * 50.0f;
```

Written plainly, `.y` and `.z` become offsets of the stores and all three share one induction pointer. The comma keeps
the +4 and +8 out of the offset. An index or a pointer held in a local also gives three pointers, but swaps
`$t2`/`$t3` with `$t4`/`$t5` in the block copy (205).

The constant: `f(D * (p->time / p->duration))` loads `D` before the `div.s` and multiplies it first
(`mul.s $f12, $f10, $f8`). With a typed struct pointer `(f32) D * (..)` gives that; with m2c's `M2C_FIELD` reads the
cast does nothing (445), and `(M2C_FIELD(..) / M2C_FIELD(..)) * D[0]` with `extern f32 D[];` does.

Failed, so not worth repeating:
- `(&pts[i][j].x)[(0, 1)]` and `pts[i][j][(0, 1)]` on an array record: 14373. `((f32 *)pts)[(0, 1) + i * 30 + j * 3]`:
  11054. `((s32)pts + 4)`: 12874.
- the comma base on y alone 10061, on z alone 11346: both or neither.
- a pointer local per row: about 10260, and the loop is no longer unrolled.
- the block copy respelled in many ways, at 205: 205 or 228.

The library now goes from m2c's untouched draft to 0 under IDO 5.3 (decomp-repair #5732):
`split_word_triple_record_copy`, `m2c_ring_rows_two_tables_unrolled_for`, `m2c_address_only_frame_matrix_slots` (15071),
`m2c_grid_rows_goto_cursor_nested_for` (14812), `ido_record_grid_store_own_base` (468), `m2c_unread_scalars_drop_all`,
`shared_float_extern_first_element_last_factor` (19), `spill_slot_copy_collapse` with the unread locals dropped (0).

One function. The scores are the judge's and the shared pointer was seen in `uopt`'s colouring list; why the comma's base
sorts after the block copy's pointers where a local's sorts before them is a hypothesis.
