---
title: A level loader over ten halfword id lists: one loop counter, one id local, a chained result (IDO -O2)
kind: function
compiler: ido-7.1 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---


What the function looked like: `aero-fighters-assaul/loadLevelDs` (479 instructions, saved best 16793). It loads a level record made of
ten `{ u16 *data; u16 count; }` lists, checks each count against a limit with a message, and then runs eleven loops, one a list and one
list twice: read an id (`lhu $a3, 0x0($t9)`), look at `table[id]` and load the resource when the entry is 0. Two of the loops first look
the id up in a remap table. The tables are `{ s32 *entries; s32 count; }` pairs behind one symbol. A sibling, `func_80226D14`, fills the
same ten lists (ido-53-buffer-end-bound-is-not-the-cursors-address.md), and gave the list type.

The source: typed records written from the target, `for (i = 0; i < level[k].count; i++) { id = level[k].data[i]; .. }` for every loop.
It was exact at the first compile (`fast_judge.py`, confirmed by the app) under `ido-7.1` and under `ido-5.3` alike, so nothing here tells
the two compilers apart and the recorded profile stayed.

What decided it, each measured from m2c's draft with the other steps in place (a fixed order of library steps that ends at 5, the frame
still to do; one step left out):

| shape in the source | score without it |
|---|---|
| plain `for` loops with a halfword subscript (m2c: a counter and a byte offset, a `do`/`while` under an `if`) | 17466 |
| one `s32 id` for all the loops (m2c: eleven `u16` locals named after `$a3`) | 9188 |
| the remap lookup as a `for` with a `break` | 3540 |
| no stale arguments on the messages: `print(&Fmt, n)`, not `print(&Fmt, n, n)` because `n` sits in `$a2` | 2175 |
| the heap pointer read again after the loop, `f(start, G)` | 1168 |
| `level = G.level = load(..);`, one chained statement (`sw $v0, 0($s6); bnez $v0; move $s4, $v0`) | 1075 |
| the table entry passed to a message as the word it is, not through m2c's `(u16)` | 320 |

- The chain only gives the target's order when the global's word is stored by name (a member, or the symbol itself). The same chain
  through a cast, `level = *(s32 *) ((s8 *) &G + 0) = load(..);`, left 2350 where the member gave 0.
- The frame is right when only the source's own locals are declared: level, counter, inner counter, id, the saved heap pointer (at
  `0xAC($sp)`, the fifth word from the top), the remapped id, then the record array of 80 bytes at `0x58($sp)`. m2c's fourteen extra
  temporaries (`id * 4`, element addresses, tested entries) are frame words too.

From m2c's untouched draft the library now gets there alone, 24441 -> 0, with decomp-repair #5923's rules
(`m2c_member_halfword_list_loops_for`, `m2c_halfword_element_webs_one_word_local`, `m2c_call_result_global_word_chain`,
`m2c_global_copy_before_loop_read_again_after`, `m2c_message_word_argument_narrow_cast_dropped`,
`m2c_word_table_element_temps_subscript`, the widened `m2c_message_call_repeated_last_argument`) and three older steps
(`m2c_key_remap_goto_scan_for`, `field_pointer_local_read_again`, `ido_spill_home_order`), run with `prove_chain.py` in four stages.

Failed on the way:

- All families in one greedy run: 720 and stuck. `field_pointer_local_read_again` was taken second, and a later child of it had m2c's
  `M2C_FIELD` macros expanded, which the other rules no longer recognise. Run it after them.
- Declaring the right frame without removing m2c's temporaries: the frame came out 16 bytes too large.

One function; the rules' effect on other drafts is in the pull request.
