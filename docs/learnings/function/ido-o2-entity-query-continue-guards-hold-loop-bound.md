---
title: IDO -O2, continue guards keep a for loop's global bound in one register; a sphere query from m2c's draft by rules (2880 -> 0)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-25
families: goto_halfword_counter_skip_test_for, for_body_test_chain_continue_guards, m2c_float_value_word_store, ido_stride_product_typed_record_table, global_step_temp_tested_as_global, m2c_pointer_table_sum_subscript
---

What the function (or case) looked like and the exact compiler and flags:

A 207-instruction N64 query (`aero-fighters-assaul` `queryEntitySpheres`) that walks a table of 0x24-byte entities with
a `u16` counter, skips an entity after three tests, tests two spheres and appends an id, a direction and a score to
three global arrays. The saved profile was `ido-7.1 -O2`; the function is `ido-5.3 -O2 -mips2` (the same exact C is 265
under 7.1, where the masked counter takes one register instead of `andi $t3, $s4, 0xffff; ..; move $s4, $t3`).

What the target shows: the loop's bound, a halfword of a global record, sits in `$v1` for the whole loop; the three
skipping `beql`s hold `addiu $s4, $s4, 1` in their slots, not a load of the bound; the entity's address is
`multu $s4, $fp` with `$fp` = 0x24.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, the app's exact judge, under ido-5.3. A typed rewrite with plain records scored 400 at the first
compile and 0 with `if (overlap != 0) { .. }` for `if (overlap == 0) { continue; }`.

From the exact C, one thing undone at a time:

- the three `continue` guards written as one `if (A && B && (p = X) != NULL) { .. }` round the body: 1010 (nested ifs
  the same); only the first test left as a guard 500, the first two 290;
- `if (!A || !B) { continue; }` for the two plain tests: still 0;
- the entity's address as a product on the pointer, `i * 0x24` or `i * 9 << 2`: 1015 to 1275;
- temporaries for the read fields, a copy of the float parameter, casts for the members (all together too), byte sums
  for the other arrays, an `s32` counter stepped `i = (i + 1) & 0xFFFF`: still 0.

From m2c's draft (with the square root's argument, which the draft had lost, put back), by rules, each step better
alone: the goto loop as a `for` with guards 2880 -> 2565, the float stores m2c typed `s32 *` 1105, the table declared as
a record pointer 160, the hit count stepped on the global 30, the pointer table read as an element 0.

Failed experiments that would otherwise be repeated:

- the element through a cast on the word global, `&((Rec *) G)[i]`: 1120, no better than the product (1020); the extern
  itself has to be a record pointer (30).
- for the last six rows (the bound in `$a0` where the target has `$v1`): declaration order, the guards' spelling, the
  other arrays typed, the parameter's copy moved or dropped: all 30. Only `M2C_FIELD(p, void ***, K)[i]` for
  `*(s32 *)(M2C_FIELD(p, s32 *, K) + (i * 4))` moved them.

What is controlled evidence and what is one function:

The guards and the record pointer are controlled (undone alone in the exact source, put back by a rule), on this one
function. That uopt places the bound's load by the paths that skip the body is read from the output, not from uopt.
