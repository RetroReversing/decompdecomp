---
title: GCC 3.0 Thumb code judged under GCC 2.96: result exits, a record size and a store run's values in shared locals (GBA)
kind: finding
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: four functions of one GBA cartridge built with
GCC 3.0, and their copies in the ROM's second half. The first uses `-O1 .. -freorder-blocks -fschedule-insns2`, the second
and third the profile above, the fourth that profile with `-fno-gcse -fno-strength-reduce`, set for the function alone.

The source change, and the measured result before and after (scores, the judge used; isolated judge on the finished C with
that one step undone, then the app recorded 0 for the finished C):

| function | rows | change | score |
| --- | --- | --- | --- |
| string compare, 35 instructions | the shared `movs r0, #1; b END` laid out behind the wrong arm | every exit written `r = K; goto out;`, with no `return K;` and no jump to a shared `r = 1` | 80 -> 0 |
| record walk, 40 instructions | shifts and adds for `movs r2, #0x18; muls r2, r4` | the record size in a local, `count * size` | 630 -> 0 |
| state change, 36 instructions | the same for a table of 12-byte records | the same | 705 -> 0 |
| state change, 36 instructions | r1, r2 and r3 rotated through a run of stores | two locals for all the values: `a` is -1, then the far member's address; `b` is the old state, then the zero. `a = -1;` stands before the read of `b` | 280 -> 0 |
| text line printer, 66 instructions | the state pointer loaded twice, `ldr r3, [r7]`, for a store and the next call | `b = G; b[i + off] = 0; b += off; s = next; f(x, y, c, b);` | 680 -> 0 (200 without `s = next` before the call) |

- The result exits: two arms with an assignment each are merged by the jump pass after `-freorder-blocks`, so the shared
  block stays in the last arm. Jumped to from the start, it is one block that the reordering places.
- The line printer also needs `p = &len; p++; p--; f(.., p);` inside its loop: with `-fno-gcse` the frame address then
  stays there instead of being hoisted.

Failed experiments that would otherwise be repeated:

- The store run with typed members, volatile stores, or the state pointer reused for the global's address or the table:
  280 at best over about 700 spellings. With both shared locals but -1 stored directly: 160.
- A two-instruction conditional arm that GCC 3.0 keeps ahead of its else arm (an ARM-mode function): 2155 at best in 350
  spellings, while the same C is exact under GCC 3.0.

What is controlled evidence and what is one function: each row undoes one step of a known match. The first, second, third
and fifth are decomp-repair #5754's rules (`thumb_result_exits_through_one_local`, `thumb_record_size_in_multiplier_local`,
`thumb_global_read_shared_by_store_and_call`); the store run is on the repair list. Why the shared locals fix the store
run was not traced in the dumps.
