---
title: A counted copy that steps only its store, and add r3, sp; adds r2, r3 at a call in a loop (GCC 2.96, Thumb)
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -fno-gcse -fno-strength-reduce
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 116-instruction Thumb text drawer. It copies a
line into a global record's buffer, draws it character by character through a work-RAM function and notes the cursor's place.
The game is GCC 3.0 (docs/learnings/finding/gba-gcc-296-near-misses-are-gcc-30.md): plain typed C is exact under a scratch GCC
3.0 `-O2`. Under 2.96 two places differ:

| target | 2.96 |
| --- | --- |
| `ldrb r3, [r0, r2]; strb r3, [r1]; ..; adds r2, #1; adds r1, #1`: only the store's pointer is stepped | both pointers stepped beside a counter; with `-fno-strength-reduce` neither |
| `add r3, sp, #24; adds r2, r3, #0` for `&n` at a call in the loop | `add r2, sp, #24` |

The source change, and the measured result before and after (scores, the judge used; isolated judge, then the app recorded 0
for the function and for its copy in the ROM's second half). All under the profile above, but for the 3.0 rows:

| C | score |
| --- | --- |
| under GCC 3.0 `-O2`: `rx = 0; ry = 0;` declared first, before the coordinates' copies | 1051 |
| under GCC 3.0 `-O2`: the zeros after the copies, the count and the text pointer, `*q++` in the call | 0 |
| that C under 2.96 | 2480 |
| the copy as a guard and a do-while, the store through a pointer set behind the guard and stepped | 375 |
| `p = &n; p++; p--;` before the outer loop and `p` passed to the call, alone | 1720 |
| both | 0 |

The order of the declarations with their values decided the prologue: write them in the order the target stores them.

Failed experiments that would otherwise be repeated (the C with both edits, or the plain C, under other flags):

- The plain C with `-freorder-blocks` alone: 2063; with `-fno-gcse` added: 380, but no edit of the copy loop then stops 2.96
  from stepping the read too (380 with the stepped store).
- Both edits without `-fno-strength-reduce`: 1095.

decomp-repair: `thumb_counted_copy_stepped_store_index_read` and `thumb_loop_frame_scalar_address_before_do` (#5755) make the two edits.

What is controlled evidence and what is one function: each row is one edit, or one change of flags, on one function. Why reload
writes the address through a second register was not read in the dumps here. Both edits are levers for 2.96, not the original's C.
