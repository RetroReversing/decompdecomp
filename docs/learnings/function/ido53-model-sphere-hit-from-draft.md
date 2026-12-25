---
title: IDO 5.3 -O2, a model-part sphere test written from a matched sibling (140 at the first compile), and why taking out one unnamed local at a time never pays
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
families: m2c_field_pointer_scaled_index_subscript, m2c_row_offset_temp_in_place, m2c_reused_float_and_word_flag_homes, ido_sp_frame_gaps, statement_slide
date: 2026-12-25
---

A 189-instruction N64 function: it walks a model's part table, pushes a matrix a part, calls a hit handler for each
active part and pops the stack by the difference of two parts' depths. It was recorded as ido-7.1 and its best was
3017, a searched draft with dead scaffolding.

Written once from the target with the record types and loop of a matched sibling (`for` with a `continue` guard and a
last-part `break`), judged in the isolated judge:

| source | ido-5.3 | ido-7.1 |
|---|---|---|
| first compile, `u8 count`, `s32 ok` | 140 | 293 |
| `s32 count`, the loop counter declared above the result | 20 | |
| the flag as `s16` | 7 | |
| the other halfword locals moved above the matrix | 0 | 145 |

So the profile was wrong, and the exact source still scores 145 under the recorded one. The app recorded 0.

From m2c's untouched draft the decomp-repair library reaches 0 too (5637, decomp-repair #5810). Two steps in it are
easy to miss:

- `spE4 = -1;` belongs just before the first call, not after the byte load m2c puts it behind (as1 scheduled it up):
  460 -> 10 by `statement_slide`.
- With only stack rows left the frame was 16 bytes too large, from locals the source did not have: the row's byte
  offset, the address made again from it, a second float for a reused register, and a word for a 0/1 flag. With the
  first two gone, neither of the others alone gets below 13; all of them together and then `ido_sp_frame_gaps` give 0.
  The frame is rounded to 8 bytes, so a search that keeps only improving steps never gets there.

`ido_local_array_declared_last` and `ido_sp_declaration_order` without those removals stop at 10 and 13.

One function; the scores are measured. That the homes are rounded to 8 bytes is read from the frame sizes, not from
the compiler.
