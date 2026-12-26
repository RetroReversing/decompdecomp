---
title: A wall collision loop, its list pointer stepped at the end of the body and every table element named by subscript
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 791-instruction N64 routine that pushes a character out of walls: a box of five corner vectors, up to four map areas, and for each area a
halfword list of wall indices, `count` first. The saved best was m2c's untouched draft (54040), its corner vectors loose `f32 spXX`
locals and the loop's latch reached by `goto`, with a copy of the next index in the slot of every branch. Written once from the
target with typed records and the callees' matched prototypes: 935 at the first compile.

The source change, and the measured result before and after (scores, the judge used; `fast_judge`, the last one the app's judge):

- `x + -30.0f` for `x - 30.0f` where the target loads `0xC1F00000`, and the record pointer loaded first: 935 -> 325.
- The wall named by subscript at every read, `T[*list].z0` and `&T[*list]`, no `wall` local: 325 -> 320. `addu` takes the scaled index first.
- The grid's pointer as the member of a record (`G.cells[i]`, not `extern u8 *G`): 320 -> 260. The store before it, through the actor's
  pointer, then stays in front of the load.
- `for (j = 0; j < count; j++) { ..; list++; }` for `j++, list++` in the header: 260 -> 0, byte-identical.

The last step is a delay slot: the target's `bc1f` to the latch holds `addiu $a0, $sp, 0x18` from the fallthrough, ours a copy of the
latch's `addiu $v1, $s6, 1`. Read from reorg.c and seen in the native cc1 under a debugger: with both steps in the header the note right
after the latch's label is `NOTE_INSN_LOOP_VTOP`, `mostly_true_jump` returns 1 and the target's thread is tried first. A step in
the body puts its own code or notes there. This is the reverse of
docs/learnings/finding/loop-vtop-note-after-skip-label-fills-slot-from-target.md, in the same pass of GCC 2.7.2.

Each finished source less one of these edits: the step 260, the record 60, the `wall` local 405 (5 when the table is a plain pointer
global), the subtraction 550, `T[*list].y0 - 10 <= top + d` for `top + d >= T[*list].y0 - 10` 60, the pointer loaded after the store 60.

decomp-repair already had the step (`for_header_steps_to_body`), the record (`global_struct_wrap`) and the load's place
(`store_run_move`). New rules: `loop_element_pointer_of_pointer_table_as_elements`, `sum_conjunct_relation_mirror`,
`float_literal_subtracted_pair_added_negative` and, for the draft, `m2c_next_index_copies_goto_latch_for_continue` (54040 -> 49647).

Failed experiments that would otherwise be repeated:

- No change to the delay slot (260): `list++, j++` in the header, nested `if`s for `&&`, `continue`, an `else { continue; }`, the platform's
  assignments in other orders.
- No change to the first store's place: ten spellings of `G[p->cell] &= 0xFE` with a scalar `G`.
- A lower score that was farther off: `T[*list].y0 - 10 <= top + d` scored 230 against 320 while two loads were in the wrong order; the rows
  lined up better.

What is controlled evidence and what is one function:

The one-edit variants are a controlled comparison on one function. The reorg reading is from the public 2.7.2 source and a trace of this function.
