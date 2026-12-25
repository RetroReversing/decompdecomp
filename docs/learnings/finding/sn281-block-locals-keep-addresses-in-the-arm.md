---
title: a symbol passed to two calls, and a record member tested in a condition, each through the arm's own local
kind: finding
compiler: SN GCC 2.8.1 -G0 -mips3 -O2
evidence: controlled
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 198-instruction N64 menu page updater, `sn-n64-281`, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`.
Two loops walk a table of `0x10`-byte menu items beside one of `0x4C`-byte records; an arm of the first looks an entry
up in a global buffer and tests it with a second call. Every saved register is in use, so one address hoisted out of
the loop too many moves all the register rows. The saved best (4345, an m2c draft with search scaffolding) read a local
it never set and passed the layout call the wrong arguments, so it was rewritten with records.

The source change, and the measured result before and after (scores, the judge used):

Isolated judge (`fast_judge`), and the app's judge for the 0. Typed rewrite, both loops a plain `for`: 3040. Then:

1. A counter for each loop: 3015.
2. The first loop's test as a `break` at its head (`while (1) { if (i >= n) { break; } .. i++; }`), which GCC does not
   rotate (`j` back to the test): 1500. The library has this step (`counted_for_head_test_endless_one`).
3. The buffer's address in a local of the arm, `u8 *stream = buffer; e = lookup(stream, 0xE); .. match(stream, ..)`: 530.
   The target builds it in the arm (`lui $v0; addiu $s2, $v0; addu $a0, $s2, $zero`); with the symbol written twice it
   is hoisted out of the loop and holds a saved register there.
4. The record's member read through a pointer in the condition, `rec = &recs[cur]`, then `match(stream, rec->key)`: 70.
   With `recs[cur].key` the offset is folded into the symbol; through the pointer the bare base is hoisted and the
   offset is added last, in the call's delay slot (`addu $a1, $a1, $fp; jal; addiu $a1, $a1, 0x8`).
5. The status call's result in a local of its own in the outer `if`'s second arm: 0. With one local for both arms the
   copy out of `$v0` comes before the `lh` of the count; with two it comes after, and the count takes `$v1`.

Undoing one step of the exact source: step 3 gives 965, step 4 gives 460, both 1435, step 5 gives 70. decomp-repair's
JSON rules `two_call_symbol_block_local` (965 -> 0) and `if_call_element_member_pointer` (460 -> 0) recover the first
two; from 1435 either one leads to the state the other finishes.

From m2c's draft the other steps are rules too, each measured by undoing it in the exact source: the call the arms reach
by `goto` with one staged argument, written in every leaf (`goto_ladder_shared_call_into_leaves`, 3070 -> 0); cursors
stepped beside the counter, all written as subscripts at once (`record_cursors_beside_counter_as_subscripts`,
`raw_cursors_beside_counter_as_record_subscripts`, 1195 -> 0; one cursor alone 870 or 575, byte sums 600); the constant
stored to `0x10($sp)` that a four-argument call lacks (`stack_constant_fifth_argument`, 1750 -> 0); a status word tested
with `& 1` declared `u8` (`call_status_local_masked_byte`, 805 -> 0). A saved best that compares a local nothing sets is a
wrong program: restore the load first (`unset_compare_local_reads_tested_field`), though the score rises (930 -> 1195).

Failed experiments that would otherwise be repeated:

- The member's address as arithmetic, `(cur * 0x1C4) + (u8 *)recs + 8` or through `(s32)recs`: no better than the
  subscript (1500 at step 2). A local for the array's base instead of the element: 450 where the element gives 70.
- The first loop as `goto loop`: 7851, against 1500 for the `while (1)`.
- The second arm's status local as `s32` or `u32`: 805; as `u16`: 200; `u8` and `s8` are exact.

What is controlled evidence and what is one function:

The undone steps and the rules' recoveries are controlled, on this one function. Why the loop optimiser leaves an
address alone when the arm's own local holds it is a hypothesis: the pass was not dumped.
