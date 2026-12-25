---
title: a GBA panel drawer's thunk calls, table index and the one colour argument loaded first (GCC 2.96)
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

A 180-instruction GBA drawing function: six calls to two work-RAM functions through libgcc's thunks (`ldr r6, =0x030006F4; ..;
bl sub_X`), a word of a ROM table picked by `a * 2 + b`, four colours chosen by an `if`, and a three-way `switch` whose arms
draw two strings, `f(0x44, 0x85, colour, text(K))`. Its arms lie after the epilogue, so it needs `-freorder-blocks`
([gba-code-after-the-epilogue-is-reorder-blocks](../finding/gba-code-after-the-epilogue-is-reorder-blocks.md)). The draft
read three of the thunks as functions of their own and the other three as casts of the literal address (6460 under the
project's flags, 3650 with `-freorder-blocks`).

The source changes, judged by the app's judge (`decomp judge-worker`), in order:

- every such call by the RAM function's name, `extern .. D_030006F4() __attribute__((long_call));`, with the globals as symbols
  and a real `switch`: 885 with an `s32` result, 345 with `void`. Here the callees are `void` (`adds r0, r7, #0` comes before
  the other arguments); another caller in the same game needs `s32`, so try both;
- the table as `extern s32 T[];` with the index in a local of its own, `i = a * 2; i += b; v = T[i];`: 140. The subscript with
  the sum in it loads the address before the sum is made, into a third register; a byte sum over `extern u8 T[]` gives
  `ldr r4, [r3, r2]` for the target's `[r2, r3]` (one row, 5);
- the colour argument written `(u8) colour` in the two arms where the target loads it first (`adds r2, r6, #0; adds r3, r0, #0;
  movs r1, #0x85`), and plain in the default arm, where it loads it last (`movs r1, #0x85; adds r3, r0, #0; adds r2, r6, #0`):
  0. The conversion makes a value of its own ahead of the argument registers, and the extension folds away, since the
  compiler knows the colours fit.

The copy of the function in the other half of the cartridge matched with the same C.

Failed: a temporary for the colour or the text in those arms, the callee without a prototype, `if`/`else` for the `switch`, and
the arms in another order all compile to the same argument order. Declaring the parameter or the colour narrow changes
the order at every call of that argument (`u8`, `s8`, `s16`, `u16` in every combination, 625 tried), never at two of three.

The byte cast in two arms of three is what this stand-in compiler needs, not proof of the source: the game's own compiler
is of the GCC 3.0 family and may order the plain argument that way by itself (hypothesis, not tested).

decomp-repair #5702 takes the draft to 0 by the library alone (3420 -> 2420 -> 690 -> 550 -> 15 -> 5 -> 0):
`thumb_work_ram_thunk_call_long_call` (its callee is no longer a pointer global kept in a high register),
`thumb_work_ram_cast_call_void_long_call`, `thumb_call_argument_byte_cast_loaded_first`, `fixed_address_indexed_array`,
`embedded_if_tree_switch`, `thumb_rom_word_table_index_local`; `discarded_result_void` makes the callees `void`.
