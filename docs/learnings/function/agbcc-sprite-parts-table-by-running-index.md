---
title: A counted loop over a fixed record table: subscript it by the running index, no pointer local
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-29
---

A 198-instruction GBA sprite routine (agbcc `-mthumb-interwork -O2`): for each part of a sprite sheet it copies one
sprite entry by DMA into a fixed table and adjusts its fields. The saved best (1305) stepped a byte pointer in a
guarded countdown, with every bit-field update written as masks. The target loads the table's address between the
loop's entry test and the counter's start (`cmp r2, #0; bne; b; ldr r1, =D; str r2, [sp, #8]; lsls r0, r3, #3; adds r5, r0, r1`),
and copies each field mask before the `ands` (`ldr r7, =0x3FF; adds r0, r7, #0; ands r1, r0`).

The source change (app's judge): a typed rewrite with a sprite-attribute record of bit-fields and `u8` locals for the
part's bytes, `for (i = 0; i < count; i++)`, scored 610 with `oam = &D[n]; .. oam++;`. With no pointer local, `D[n].f` at
every use and `n++` before the part's step, it is 0. `part++; n++;` or `n++` in the `for` header is 60, and `D[n + i]` 120.
As edits of the saved best: the fields as members 1005, the frame counter as an extern 685, the running index with the
counted `for` 5, two `u16` locals as `s16` 0.

Failed: the countdown `for (i = count; i != 0; i--)` on the finished source, 3190; the masks written out in it, 5057;
one-member bit-field records at each halfword instead of the whole record (1685 from the best, 5550 from the finished
source); earlier passes over the constants, the pointer pool load and the counters left 1305 unchanged.

One function. The rows show the loop pass making the pointer after the entry test; that it is loop.c's reduction of
the subscript is inferred from the order of the instructions, not read in a dump. decomp-repair #7907:
`thumb_sprite_attribute_updates_as_record_fields`, `thumb_set_literal_pointer_local_as_global`,
`thumb_byte_cursor_countdown_as_running_index`, `thumb_stepped_element_pointer_as_running_index`.
