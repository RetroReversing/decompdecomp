---
title: A flat table's row and column summed first, a void callee's lost result, and a vector's z update sunk below the next copy (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Three functions of one game, each stuck between 425 and 450 for 15 to 22 attempts, each exact in the first or second
batch of candidates.

- **A row of flags merged from a byte table of run-time width, two `u16` loops (67 instructions, 425 -> 0).** The target
  has `mult; mflo $v0; ..; addu $v0, $v0, $a0; addu $v1, $v1, $v0`: product plus column first, then the base, and the
  element loaded before the global it is masked with. That is `table[rows[i] * width + j] & mask` on a `u8 *` global. The
  draft held the table's base in an `s32` and wrote `mask & *(u8 *)(base + rows[i] * width + j)`. Swapping the `&` alone
  is 215, grouping the sum alone 710, both 0. A greedy chain took the swap, commuted the product (15) and stopped.
  Rule: `flat_table_row_column_grouped`.
- **Nothing but nested calls (55 instructions, 431 -> 0).** `jal f; ..; jal g; move $a0, $v0` hands `f`'s result to `g`, though
  `f`'s own matched C returns `void`. m2c's draft (1625) says so with `g(unset_v0)`; the attempts after it dropped
  that name, discarded two results and ended at 431 with a wrong program. Read `move $sN, $v0` in the delay slot of the
  *next* `jal` as the result of the call before it. From the draft the library now goes 1625 -> 5
  (`straight_line_temp_flatten`) -> 0 (`void_result_next_call_first_argument`, which reads a nested call too).
- **Two camera points turned and moved by an object (122 instructions, 450 -> 0).** m2c writes `v.x += ..; v.y += ..; w.x = A;
  w.y = B; w.z = C; v.z += ..;`, because the first scheduler moves the copy's `lwc1` up between the `add.s` and leaves
  the last `swc1` for the end. The source has `v.z += ..` straight after `v.y += ..`. The recorded match still has a `do { } while
  (0)` around the second point's last two updates and a plain block; without them the reordered form is 885, so
  what the original wrote there is not known. Rule: `sunk_global_vector_z_update_back`.
