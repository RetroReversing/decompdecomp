---
title: A sphere query over a grid of tiles, the cell's maximum summed from its minimum's local, and a store pair on one line (IDO 5.3)
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: controlled
date: 2026-12-25
families: m2c_negated_byte_member_argument, m2c_float_value_word_store, m2c_masked_result_member_bound_loop_for, m2c_two_index_end_word_loops_nested_for, loop_nested_tail_guards_continue, m2c_grid_element_index_word_local, m2c_offset_pair_argument_loop_for, ido_float_sign_store_arms_line_join, m2c_box_reject_sums_inline, ido_spill_home_order
---

A 392-instruction N64 function rejects a sphere against a terrain's box, walks the cells it covers and tests every object of
each cell. Its searched best stood at 3724 under `ido-7.1`. A halfword argument narrowed through a fresh temporary
(`sll $a0, $v0, 16; sra $t0, $a0, 16; move $a0, $t0`) says `ido-5.3`: the same typed C scored 910 there and 2903 under 7.1.

From typed C written by hand from the matched sibling (a segment query over the same grid), each step measured under 5.3:

| edit | score |
| --- | --- |
| records, subscripts, `for` loops, `continue` guards | 910 |
| the hit count kept before the tests is itself the later loop's counter: `n = count; .. for (; n < count; n++)`, not `for (n = first; ..)` (an extra `move`) | 600 |
| the cell's index in a local, `n = j * w + i; cell = &cells[n];` (`addu $v0`, where the unnamed one takes `$t6`) | 85 |
| `if (v < 0.0f) A[c] = v; else A[c] = 0.0f;` on one line (the order of the two `lui %hi(A)`) | 75 |
| `y0 = box->minY; y1 = y0 + box->cellH;`, the maximum summed from the local and not from the member again | 0 |

## The last step

At 75 only `$f0`, `$f2`, `$f12` and `$f14` were permuted among four shared loads in front of the loops (two minima, two cell sizes).
The cause was inside the loop: `y1 = box->cellH + box->minY` reads `box->minY` once more. Reading the local instead gives every
register. The x pair, set before the loop, may be written either way. (Why is a guess: one read fewer in a loop lowers the
shared value's rank in uopt.)

Naming the two minima in locals also fixes the registers (16, or 6 with the one-line store), but the names have homes
and every spill below them is 8 bytes low. Reusing the cell's minimum for them scores 1214.

So: when shared loads swap registers in front of a loop, look for the same member read inside the loop before naming anything.

## From m2c's draft

decomp-repair #5795's rules and seven older ones take the untouched draft 6463 -> 0 in one `prove_chain.py` run of picked families.
The large steps:

- `f((s16) ((s32) byte * -1), ..)` as `f(-byte, ..)`: 6463 -> 4571.
- `*(s32 *)(A + i * 4) = f` with a float `f` converts it; the target stores the float: 4571 -> 2951.
- two nested loops m2c ends with `end = n + 1; .. while (end != t)` as `for (..; i <= n; ..)`: 2099 -> 1654.
- the bit test and the empty arm `if (f(..) == 0) { } else { .. }` as `continue` guards: 1654 -> 1030. Taken one at a time: turning the last
  test, which holds only a loop, into a guard as well stalls the run at 534.
- the index local: 821 -> 334.

`ido_spill_home_order` then orders the declarations (34 -> 0), once every m2c temporary that the source did not have is gone.
With those temporaries left in (58), the frame rules stop at 27.
