---
title: IDO -O2 float tables built in the frame are filled element by element; m2c names 36 scalars in the scheduler's order
kind: function
compiler: ido-7.1 and ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

`func_803007C8` (`initCraftParts`) of `aero-fighters-assaul` (N64, 182 instructions), the profile above. The target
stores 36 float constants to 0x78..0x104 of the frame, grouped by the register that held each constant, then runs a loop
with one pointer into each of three tables and compares the first pointer with frame addresses
(`beq $s1, $s7`; `addiu $t8, $sp, 0x94; beq $s1, $t8`). m2c's draft has 36 scalars (`f32 sp104; .. s32 sp78;`),
`var_s1 == &sp7C` and `while (var_s1 != &spA8)`, and does not compile. Earlier agents' best stood at 3566.

The source change, and the measured result before and after (scores, the judge used):

Written from the target, judged with `fast_judge.py`: records for the craft and its parts, `f32 x[12]; f32 y[12];
f32 z[12];`, one counter, `if (i == 1 || i == 4 || i == 7 || i == 10)`. uopt turns the counter into the pointers and the
compares into the addresses by itself.

- stores row by row (`x[0] = ..; y[0] = ..; z[0] = ..; x[1] = ..`): **10** at the first compile
- the same source with the stores table by table (all of `x`, then `y`, then `z`): **3861**
- `vt->d34 + (u8 *) &p->parts[i]` in place of `(u8 *) &p->parts[i] + vt->d34` in the two virtual calls: 10 -> **0**

The order of the constant stores decides every register of the block: a grouped order in the listing is the scheduler's,
not the source's. The C is exact under `ido-7.1` and `ido-5.3`; written as C++ with real virtual calls it is exact under
`ido-7.1-ncc` and `ido-5.3-ncc` too, so nothing in this function tells the four apart. (Under NCC a class's vtable
pointer comes after its data: members past it belong in a derived struct, else its loads are at the wrong offset, 300.)

From m2c's draft (decomp-repair #5815 and existing families): `m2c_frame_scalars_walked_as_float_tables` none -> 8618,
`float_literal_global` 5629, `m2c_frame_table_cursors_counted_for` 2690, `target_call_arity` 2130,
`row_address_word_parameter_pointer` 1975, `m2c_temps_written_in_place` 1928, the stores sorted by element (by hand,
repair request 1798185515-cadd) 3671, `float_argument_bits` 50, `m2c_unread_scalars_drop_all` 0.

- A word literal for a float argument (`setObjectAngle(p, 0x43870000)` under an `s32` prototype) costs 3600 here, since
  the target keeps it in a saved float register, but only shows once the stores are in order.
- `0` and `0.0f` are two constants to IDO: `y[0] = 0; y[9] = 0.0f;` loads zero twice.
- `(s32)` on a row's address passed to a word parameter gives the frame 8 bytes too many (110 -> 0 without the casts).

Failed experiments that would otherwise be repeated:

- Swapping stores one or two at a time from m2c's order (`store_run_move`, `store_run_order`, `adjacent_array_store_order`,
  `local_store_group_swap`, `matrix_store_order`, `independent_statement_swap`: 458 children and 200 merges from 1975):
  none better.

What is controlled evidence and what is one function:

The store orders, the zero and the casts are each one change on otherwise identical source. One function.
