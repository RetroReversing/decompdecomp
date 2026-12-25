---
title: A name-field scroller, exact as typed C under GCC 3.0, then under 2.96 with a stepped copy and no strength reduction (GBA)
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -fno-strength-reduce
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 114-instruction Thumb function that copies a name's
lines into a buffer, sums the letters' widths and trims from the end until the sum fits. Its best was 5580 after four
attempts in m2c's spelling, with `u8 **gp = (u8 **)0x03001C3C;` and byte offsets.

The source change, and the measured result before and after (isolated judge; the app recorded 0 for it, and its copy in the
ROM's second half matched from the same C):

- Typed C with the record's members and the pointer global by symbol, plain `for` loops and the short case first
  (`if (count == 1) { return D->last; }`) was exact at the first compile under a scratch GCC 3.0 `-O2`.
- The same C under 2.96 is 2820, and 3365 with `-fno-strength-reduce`. With the copy loop's store through a stepped pointer,
  its read left indexed, it is 2820 and 0. Neither the flag nor the loop is worth anything alone.

From the old best under the final flags, each step on top of the one before:

| step | score |
| --- | --- |
| the old best | 6565 |
| `if (t <= limit) { break; }` first in the trim loop, or the outer arms exchanged (`branch_orientation`) | 6100 |
| `*gp` as the global's symbol (`thumb_double_pointer_local_as_pointer_global`) | 5675 |
| the copy loop with a stepped store (`thumb_counted_copy_stepped_store_index_read`) | 2000 |
| `D[0x460 + i]` as a member array's element (`arm_offset_byte_array_member`) | 60 |
| `else { r = X; } return r;` as a leading `return X;` (`thumb_else_result_as_leading_return`) | 0 |

The last step's rows: the target loads the member into r0 and jumps to the epilogue; one result local puts it in the local's
saved register, and the scratch registers before the next call move by one (r3, r1 for r1, r2).

Failed experiments that would otherwise be repeated: `-fno-gcse` (2625) and `-mno-sched-prolog` (2880) in place of
`-fno-strength-reduce`; stepping the frame address up and down, which a neighbour with the same loop needed, changes nothing here.

What is controlled evidence and what is one function: each row is one edit on one function. The stepped store is a lever for
2.96, not the original's C. The rules are in decomp-repair #5764.
