---
title: IDO 5.3 -O2 variadic list query, a zero-terminated va_arg loop left by a break and a bound pair set as last = first = sel
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

`aero-fighters-assaul/func_80209078` (289 instructions, recorded as `ido-7.1`, saved best 5466): reads filters of three
words each from its variadic tail into three `s32 [32]` arrays, then walks two tables of vertex lists and collects the
ids of the vertices that pass every filter. Several agents had released it over its frame (0x218) and the varargs walk.

**Compiler.** The first typed source had the target's frame size under `ido-5.3` and one 8 bytes too large under
`ido-7.1`. The sign in the target was a value computed into a temporary and moved (`sll $t9, $s1, 16; or $s1, $t9, $zero`).

**What decided it** (typed from the target, scores under `ido-5.3`):

- `while ((i = va_arg) != 0) { .. }` 5845. IDO turns the loop round and strength-reduces the three arrays. Written
  `while (1) { x = va_arg; if (x == 0) { break; } .. }` with `x` in another local: 32. The target tests at the top and
  branches back to it twice (`bnez $at, top` for "not full", then the report call and `b top`).
- A local of its own for the word tested (`type`) instead of sharing `last`: it is the missing word below the arrays,
  32 -> 20.
- `last = first = sel;`, not `first = last = sel;`: the first value set is the one loaded (`lw $v1; .. move $v0, $v1`),
  20 -> 0. `first = sel; last = first;` is exact too, `last = sel; first = last;` is not.
- The second word of an entry goes through the later loop counter `j` (a frame slot, stored and loaded back) and the
  third through `k`: both are the counters used again below.

**From m2c's draft** (9400) the library now reaches 0 alone, in one `prove_chain.py` run with eleven families
(decomp-repair #6182: `m2c_variadic_word_triples_goto_loop_while`, `m2c_three_frame_cursors_flag_calls_sum_for`,
`m2c_shared_bound_default_ladder_else_if`, `m2c_full_list_append_stepped_back_pointer_subscript`,
`m2c_parallel_frame_arrays_append_capacity`, `m2c_inclusive_end_slot_table_offset_for`,
`m2c_slot_counter_stepped_copy_member_bound_for`, with `m2c_loop_element_product_as_shift` and
`m2c_suffixed_webs_one_local` widened).

- With the counter in the frame, the row address `rows + (j * 0x10)` is strength-reduced into a second frame word;
  `rows + (j << 4)`, or a subscript on a 16-byte record, is not (2467 -> 0 with everything else in place).
- m2c sizes the three arrays at 16 words. The test after the append (`if (n >= 0x20)`) gives the real size.

One function; the seven new rules fitted no other raw draft of this project.
