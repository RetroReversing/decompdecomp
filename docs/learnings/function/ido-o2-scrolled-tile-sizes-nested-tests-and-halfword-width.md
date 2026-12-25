---
title: IDO -O2 scrolled tile sizes: a tested pointer read again in a nested if, and a halfword's float ladder decided by the local's width
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 220-instruction N64 function that calls a texture's load display list and then sets up to three tile sizes, each shifted by
a scroll record's offsets: `s = r->x * width * 4.0f; t = r->y * height * 4.0f;` and one packet. The saved best was 4715.
ido-7.1 and ido-5.3 give the same code. In the target two of the three blocks convert the width and height with a sign test
(`lhu; mtc1; bgez; cvt.s.w`, then 2^32 added) and the third without one.

The source change, and the measured result before and after (scores, the judge used):

Typed source from the SDK's macros: 915 on the first compile, 25 with both tests nested, 0 with the table entry written out
twice (`fast_judge.py`; matched in the app). One edit at a time from the exact source:

| edit | score |
|---|---|
| `r->x * (s32) tex->width` for `r->x * tex->width` | 5390 |
| the third block's `s32 w, h` as `u16` | 2505 |
| `if (p->a != NULL) { r = p->a; if (r->on) { .. } }` as `if (p->a != NULL && p->a->on) { r = p->a; .. }` | 960 |
| a record local of its own in the second block, not the one the others use | 85 |
| the entry in a local, `d = T->e[p->k]; w = d->w; h = d->h;`, not `T->e[p->k]->w` and `T->e[p->k]->h` | 25 |

- The ladder: IDO's C front end converts a `u16` as an unsigned word, so a halfword member in a float product has the
  `bgez` and an `s32` local that holds it does not. The ladder on a halfword is therefore no sign of the C++ front end,
  and needs no `(u32)` cast (with and without it: 0).
- The entry: IDO loads it once either way. As a named local it is coloured before w and h, unnamed after them.

m2c's untouched draft goes to 0 by rules (decomp-repair #5826): 10930, `m2c_unsigned_to_float_ladder_fold` 8650,
`m2c_global_cursor_step_from_itself` 7825, `m2c_halfword_float_operand_word_local` 6085,
`m2c_global_cursor_taken_after_float_words` 3925, `m2c_tested_member_pointer_nested_read` 3485,
`halfword_scaled_integer_global_subscript` 3275, `m2c_pointer_table_sum_subscript` 3255, `m2c_field_record_view` 1990,
`m2c_unsigned_float_operand_in_place` 145, `m2c_sibling_blocks_converted_pair_locals` 105,
`m2c_sibling_blocks_converted_pair_record` 25, `m2c_member_indexed_entry_read_again` 0.

Failed experiments that would otherwise be repeated:

- `m2c_unsigned_float_operand_in_place` before `m2c_field_record_view`: 3255 -> 4955. After it: 1990 -> 145.
- Merging m2c's locals one pair at a time (`disjoint_local_merge` and its relatives): 145 -> 115, then no better.
- The same source as C++ (`ido-7.1-ncc`): 3455 on the first form, where C gave 915.

What is controlled evidence and what is one function:

One function, edits judged one at a time. Why the unnamed entry is coloured later is read from the registers, not from the
compiler. See also ido53-polygon-writer-vertex-count-shift-and-cursor-step.md, a packet writer of the same game.
