---
title: IDO 5.3 -O2 record loop: guards as continue give the float parameters their registers, and a tested limit's address is a second name
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 240-instruction N64 function that tests a segment against each entity's bounding sphere and collects the hits, saved at
2408 under the project's `ido-7.1` with the flags above. It is IDO 5.3: the counter is narrowed through a temporary
(`addiu $s3, 1; andi $t3, $s3, 0xFFFF; slt $at, $t3, $v1; bnez; move $s3, $t3`), where 7.1 writes `andi $s3, $s3, 0xFFFF`.
The same typed C scored 1470 under 7.1 and 1350 under 5.3.

The source change, and the measured result before and after (scores, the judge used):

`fast_judge.py`, under 5.3; the app then recorded 0. From the saved best, each step a library child:

- 2270 -> 1443: `if (n > 0) { do { p = ..; if (A && B) { WORK } t = (i + 1) & 0xFFFF; i = t; } while (t < n); }` as
  `for (i = 0; i < n; i = (i + 1) & 0xFFFF)` with `if (!A) { continue; } if (!B) { continue; }`. On the exact source, nesting
  the two tests instead is 2235: the saved float registers of the parameters move from the prologue on, and the
  compared 0xFFFF loses its register (`halfword_masked_do_while_guards_continue_for`).
- 1443 -> 533: `andi $t6, $v0, 0xFFFF; bne $s6, $t6; andi $v1, $v0, 0xFFFF` after a call is a `u16` local set from a word
  result (`call_result_all_ones_compare_u16_local`).
- 533 -> 78: the resource record's address computed before the channel's (`store_run_move`).
- 78 -> 0: a table's capacity, tested and then passed by address to the overflow report, was held in a pointer local. The
  target builds its address apart for the read and for the argument. With one name for both, IDO counts two uses in the loop
  and hoists the address, which pushes another global's address back into the loop (1350 with everything else right). The
  argument under the address's other name, `&D_xxxxxxxx`, is exact (`tested_halfword_address_local_second_name`,
  `tested_halfword_address_argument_second_name`). Then declaration order, the null stores' order and the id read as a
  record member (`base_offset_member_index`).

Failed experiments that would otherwise be repeated:

- The capacity as a one-member record, an array, a `volatile`, or behind an integer cast: all 1350, still hoisted. The
  capacity and the entity count as members of one record: 2590.
- A `u16` counter: 1918 (another saved register and a `move` before the store). C++ under `ido-7.1-ncc`: 3040 to 3965.

What is controlled evidence and what is one function:

One function. That the limits are members of one record in the original is a hypothesis (they are consecutive halfwords);
the second name only stands in for whatever kept the two address expressions apart.
