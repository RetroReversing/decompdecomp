---
title: a flag tested beside a masked compare without a short circuit, and a frame vector declared in the block that fills it
kind: function
compiler: KMC GCC 2.7.2 -O2 (gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2)
evidence: verified
date: 2026-12-26
---

What it looked like: 704 instructions, two nested loops round a line-against-walls test, whose body is the corner-point code of the
matched function just before it (docs/learnings/function/kmc-camera-corner-points-one-record-whole-arms.md). Saved best 31121,
m2c's draft. Two shapes of its own: `lhu; andi 3; sltiu $v0, $v0, 1; and $v0, $s4, $v0; beqz` for a flag and a compare, and frame
slots 0x18 (a vector), 0x28 (a pointer), 0x30 (a second vector), 0x40 (a second pointer).

The source change (app's judge): typed from the neighbour's C and its record, 1877 at the first compile, 0 with the three edits below.

- `if ((ok != 0) & ((w->flags & 3) == 0))`: a comparison on both sides of one `&`. `ok && ..` gives two branches (1740 with a `u8`
  flag, 1420 with an `s32` one); `ok & (..)` with the bare flag a branch and `move $v0, $s4` or `andi $v0, $s4, 1` (1320). The flag's width
  does not matter once it is compared (`u8`, `s16` and `s32` are all 0), and `ok > 0` does as well.
- The second vector and pointer belong to the block that uses them. An aggregate gets its frame slot when its scope opens, a scalar
  when its address is first taken: declared at the top, the vector goes below the first pointer (53 from the exact source, stack rows only).
- The tested call returns `u8` (`andi $v0, $v0, 0xff` before each `beqz`; an `s32` prototype is 200).

From the draft: `m2c_absolute_differences_compared_goto_ternaries`, the record (on the repair list, 1798310668-1371, no family yet;
27672), `loop_else_break_all` 12229 (both m2c goto loops), `join_tail_arm_inline` twice 6921, `tail_statement_into_arms` 6413,
`else_single_arm_swap` six times 4223, then four new rules (decomp-repair #7350) and one old one: `flag_and_masked_compare_not_short_circuit` 2909,
`m2c_spilled_halfword_parameter_shift_in_place` 2169 (`sp54 = arg0 << 0x10; .. f(sp54 >> 0x10)` is the `s16` parameter),
`m2c_passed_vector_one_unset_word` 275, `m2c_passed_vector_and_pointer_in_call_block` 245, `arm_store_tail_run_into_both_arms` 0 (three
statements after an `if`/`else` copied into both arms at once; one at a time they score 580 and 845).

One function; the flag, scope and prototype figures are controlled (one aspect undone from the exact source).
