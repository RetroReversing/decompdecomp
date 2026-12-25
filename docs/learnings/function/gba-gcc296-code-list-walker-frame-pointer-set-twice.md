---
title: A code list walker whose two-word frame buffer takes the registers of its counter
kind: function
compiler: camelot-gcc GCC 2.96 -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a loop that copies two words to a frame array, hands it to a callee and tests the words (`mov r6, sp; mov sl, r6; ldm r5!, {r3}`).
The target has the counter in `r4` and the cursor in `r5`; ours had the frame address in `r4`. `-O2 -freorder-blocks`.

The source change, and the measured result before and after (scores, the judge used): 4120 (saved best) -> 0, recorded by the app for this function and its copy. Under GCC 3.0 a plain `while` loop is exact once the
shift `n = count >> 1` is written after the first call. Under 2.96 the same C is 1090, then:

- the byte global the loop writes is `volatile`, so `loop.c` does not turn the first of two `*p++` steps into a separate value, and the results go
  through a local with `goto end`: 1090 -> 60.
- `if (n != 0) { b = buf; b++; b = buf; }` before the loop, with the reads of the second word through `b`: 60 -> 0. Both the
  array's address and its copy then carry the REG_EQUAL note that makes local-alloc halve a register's priority, as 3.0 does for every frame address.

Failed experiments that would otherwise be repeated: `b = buf; b++; b--;` leaves the note on one of the two registers only (25, with `r8` and `sl` swapped). The pointer set before the
loop without the `if` was 130, set inside a `for` 1685. A `u8` or `u16` buffer was 980 at best, and `-fno-gcse` did not help before the last step.

What is controlled evidence and what is one function: one function and its copy. Rule: decomp-repair `thumb_frame_array_pointer_set_twice` makes the last step (60 -> 0).
