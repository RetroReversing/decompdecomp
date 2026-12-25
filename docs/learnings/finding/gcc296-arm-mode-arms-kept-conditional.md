---
title: GCC 2.96 ARM mode, arms kept as conditional instructions in line (`strbne`, `addls`): one `if` per statement, and instructions that vanish
kind: finding
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

ARM-mode loops (built without `-mthumb`) of a game whose code fits GCC 3.0, matched under 2.96. The target runs short arms in line as
conditional instructions (`strbne r3, [r2], #1`; `addne`; `bne`, or `strbeq`/`strbne` pairs); 2.96 merges the arms, moves them out of line, or
makes a select of them. Five functions and their five copies elsewhere in the ROM, all but one copy recorded as matched by the app; the scores
below are the isolated judge's, with the flags added to `-O2 -mthumb-interwork -mcpu=arm7tdmi`.

| function | flags added | plain C | exact |
| --- | --- | --- | --- |
| run-length decoder | none | 910 | 0 |
| least used byte of a histogram | `-freorder-blocks -fno-strength-reduce` | 120 | 0 |
| run-length encoder | `-freorder-blocks -fno-thread-jumps` | 4310 | 0 |
| size of the encoded data | `-freorder-blocks -fno-thread-jumps -fno-gcse` | not measured with these flags | 0 |
| repeated text call with stack arguments | `-freorder-blocks -fno-schedule-insns2` | 765 | 0 |

The levers:

- **One `if` per statement on an unchanged test.** `if (a != b) { *p++ = v; n++; continue; }` becomes three `if`s. cse shares the compare, and
  jump.c no longer merges the arm with another that ends the same way (910 -> 0). For `if (v < min) { best = i; min = v; } p++;` it also takes
  `p += 2; p--;` (split alone 250, step alone 120, both 0). decomp-repair #5765 has both as rules.
- **A dead 64-bit assignment**, `long long d; d = (s8) n;` with `d` never read. All of it is deleted, but its clobber is there while jumps are
  analysed. After an empty `if (c) { }` and before the first real `if (c)`, the jump gets no branch probability and `-freorder-blocks` leaves the arm
  in place. As the last statement of a one-statement arm it stops the arm becoming a select. Without these the encoder is 2340.
- **A zero only combine can see**: `z = n & 1; old = run + (z >> 1);`. cse cannot fold it, so `old` stays a copy of its own (365 without it).
  With the shift in a later block the `and` lives, dead, until flow2, and changes the allocation priority of what it reads.
- **`do { size += 3; } while (0);`** keeps the add after the stores before it: the loop notes stop the scheduler (60 without it).
- **A stack parameter read through its address**, `k = *(volatile s32 *) &n;`, keeps the load where it is written.
- `-fno-schedule-insns2` lets the local allocator reuse at once a register whose value dies in the instruction before (210 without the flag).

What the passes do was read in 2.96's source and its `-da` dumps; the scores come from taking one lever out of the exact source. The dead
assignments, the hidden zeros and the volatile reads are scaffolding for 2.96, not evidence of what the game's source said.
