---
title: An N64 stage setup with two unrolled loops and a switch from m2c's draft to 0; a call's unnamed result takes a word at the frame's bottom (IDO 5.3 -O2)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

A 229-instruction stage setup (`setupStageRecord`, was `func_80312FE0`, aero-fighters-assaul): ten words cleared behind a
pointer member, a `switch` on the stage, a row of loader calls, three parallel arrays reset 49 times, a pointer defaulted
from a global, then a seven-word float table copied to the stack. It was filed under IDO 7.1 with a best of 2783 (1804
under 5.3). The copy through `$at` (`lw $at; sw $at`) says IDO 5.3.

**By hand:** one typed rewrite from the target, not from the best: records for the parameter and the slot, `for` loops, a
`switch`, the table and its float local declared last. 3796, then 2491 with the second loop's stores and one arm's stores in
the target's order, 1 with a counter of its own for the first loop, 0 with the object call's result in a local.

**By the library, from m2c's untouched draft** (the isolated judge, each step improving alone):

| step | score |
|---|---|
| draft | 12536 |
| `symbol_block_copy` | 9828 |
| `m2c_single_integer_argument_float_guess` | 9693 |
| `block_copied_table_float_element_argument` | 8198 |
| `m2c_member_words_unrolled_for` | 7508 |
| `m2c_parallel_arrays_unrolled_for` | 1908 |
| `m2c_word_parameter_float_store` | 1453 |
| `m2c_word_pointer_field_byte_argument` | 1303 |
| `switch_label_shared_literal_store_into_arms` | 744 |
| `record_pointer_member_store_local` | 468 |
| `struct_retype_temp_inline` | 140 |
| `null_member_default_global_reread` | 23 |
| `repair_locals_table_below_sp_homes` | 1 |
| `call_result_member_store_local` | 0 |

The loop, float parameter, shared store, null default, frame order and call result rules are decomp-repair #5671; the byte
argument and the store local in this form are #5673.

- **Two loops need two counters.** `for (i = 0; i < 10; i++) { rec->slot->w[i] = 0; }` was not unrolled at all while a later
  loop used the same `i` (`addiu $v0, $v0, 4; slti $at`); with a `j` of its own it is unrolled by four behind two odd
  passes, as in the target. The same source apart from that, written with `!=`: 2391 shared, 1 with its own.
- **A score of 1 that a pad turns into 25.** The table sat one word too high with the frame's size right, and an unread word
  above it made the frame 8 bytes too large. `f(p, 1)->b = 0` with no local for the result costs a word at the bottom of the
  frame; `q = f(p, 1); q->b = 0;` is the same code with the word among the locals. So when a pad overshoots, look for a
  call result used as an address.
- **`lui $t4, %hi(G); lw $v1, %lo(G)($t4)` against `lui $v1; lw $v1, %lo(G)($v1)`:** the target's value is no named local, it is
  the member read again (`if (p->f == NULL) { p->f = G; } p->f->x = ..`).
- `mtc1 $a2` at the top and a `swc1` of it: an `f32` parameter that m2c typed as a word.

Failed experiments:

- The first loop as five pairs of words with the shared counter: 2491. `j += 2` over pairs, its own counter: 2376. A `u8`
  counter of its own: 3156.
- `void` for the callees m2c typed as returning a word, in place of the result local: no change (25 with a pad).
- `ido_sp_frame_gaps` at 1: 25, for the reason above.
- `switch_arm_label_copy` for the shared store: it leaves the temporary, whose frame word costs 25 at the end.

One function's evidence. The second counter and the result local were each tried alone under the judge.
