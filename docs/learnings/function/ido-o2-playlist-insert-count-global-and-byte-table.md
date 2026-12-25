---
title: IDO -O2 sorted insert into a byte table, the count global read in place, records behind a word global as named members, two store orders
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 339-instruction N64 function that puts a sound emitter's id in a table of 16 bytes kept in order of priority: a clean-up
arm, an empty-table arm, a loop that finds the place, drops the last entry when the table is full and moves the rest up
one, and two arms for "no place found". Message calls everywhere, a count global, a global pointer to 0xB4-byte records.
Exact under both `ido-7.1` and `ido-5.3` with the flags above. The saved best (4708) was a searched m2c draft with a
frame of 0x98 where the target has 0x60; eight notes asked for a rewrite.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, then the app: 0. Written from the target with the matched neighbours' record type, the first compile
was 110. Then five edits judged together gave 0:

- `T[0] = id; count++;`, not `count++; T[0] = id;`: the target stores the count first, but numbers the temporaries value
  first (`lbu $t5` for the id, `lw $t6` for the count). Two places;
- `print(Fmt); found = 1;`, not the reverse: the store is in the call's delay slot both ways, but the constant is built
  after `addiu $a0, %lo(Fmt)` only when it comes second;
- `p = &recs[id]; found = 0;`, not the reverse (two `sw` to the frame exchanged);
- the loop's sum of two members of one element written last operand first (`recs[T[i]].b + recs[T[i]].a` where the target
  loads `a`, then `b`): 20 the other way round. Through a pointer local the written order holds (the sum before the loop).

Single changes to the exact source, each undone alone:

| form | score |
|---|---|
| the count read into a local before the full-table test (m2c's `temp_a2`) | 4146 |
| `extern u8 T;` with `(&T)[i]` for `extern u8 T[];` | 3545 |
| the records reached by `offset = id * 0xB4` in a local | 11458 |
| the loop's element in a pointer local | 157 |
| a word local for the priority as well as its frame slot | 15 |
| a byte local for the slot number tested, then used as an index | 8 |
| declarations in m2c's order | 7 |

The message function's prototype was `void`: with m2c's word result four values sit in `$v1` for `$v0` (60).

From m2c's draft, 9349 -> 0 in one `prove_chain.py` run of 18 picked families, with decomp-repair's
`m2c_goto_flag_loop_over_global_count_for`, `m2c_shift_up_cursor_do_while_for`, `m2c_byte_global_elements_as_array`,
`m2c_word_table_byte_member_elements`, `m2c_unknown_symbol_byte_store_subscript`, `m2c_tested_table_index_named_once` and
`ido_frame_flag_set_after_message_call`. m2c's `goto` into the outer else arm costs nothing: it can stay.

Failed experiments that would otherwise be repeated:

- The records as a union with word and byte arrays (`r.w[0x88 / 4]`, `r.b[0xAD]`): the element read written last is
  loaded first even through a pointer local, so the sum before the loop comes out exchanged (170). Named scalar members
  keep the written order there. When a record's layout is unknown, a union of one padded struct a member does it.
- A single rewrite of the count local that also turns m2c's left-over third arguments (`print(&Fmt, i, (u8) var_a2)`)
  into the global: they then look like real arguments and stop the chain at 305. Drop them in the same step.

What is controlled evidence and what is one function:

The table of single changes is controlled on this one function. The order of two loads in a sum of one element's
members has been seen in other functions of the game; the rest is one function.
