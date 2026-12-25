---
title: "`ldr r3, =G; adds r2, r3, #0; ldr r3, [r2]` at a loop's end: the global's address through a local set twice (GCC 2.96, GBA)"
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -fno-strength-reduce -fno-gcse
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: an 80-instruction Thumb list printer,
`for (i = 0; i < G->num; i++) { f(i, G->list[i]); if (h(i, &e)) { .. copy e.name to a buffer .. } else .. }`, in a game built by
GCC 3.0 (docs/learnings/finding/gba-gcc-296-near-misses-are-gcc-30.md). The target steps the member's offset in r7 from `0x38`,
keeps `&e` in r5 but reads its first word off the stack pointer, and at the loop's end loads the global's address into r3,
copies it to r2 and reads through r2, which the next pass uses again.

The source change, and the measured result before and after (scores, the judge used; isolated judge, then the app recorded 0
for the function, and its copy at another address was matched by the app from the same C):

| C | compiler | score |
| --- | --- | --- |
| the plain `for`, the global a literal address (`*(Sav **) 0x...`) | scratch GCC 3.0 `-O2` | 1440 |
| the same, the global by name (`extern Sav *G;`) | scratch GCC 3.0 `-O2` | 0 |
| the same | 2.96, seven flag sets | 1650 to 3605 |
| guarded `do`/`while` with the offset, `q = &e` and `g = &G` each set behind the guard, `g = &G` again at the loop's end, the first word read as `e.id` | 2.96, flags above | 365 |
| both sets of `g` through a local, `u = &G; g = u;`, and the bound read as `(*u)->num` | 2.96, flags above | 0 |

- Name the global before anything else: the literal address alone cost 1440 under the right compiler.
- The copy loop writes through a copy of the buffer's pointer, `d = buf; n = 0; b = d; .. b[n] = *p; .. d[n] = 0; f(d);`: `buf[n]`
  gives 1065 in place of the 365, `b` alone 920.
- `-fno-strength-reduce` keeps 2.96 from turning the copy loop into a countdown; the offset stepped by hand replaces what the pass
  does in 3.0. `-fno-gcse` keeps the first word on the stack pointer.

Failed experiments that would otherwise be repeated, from the 365:

- `u` set only at the loop's end: 1640. With a second set elsewhere it is 0 (seven places tried, a dead
  `u = 0;` too), except when the loop's guard also reads through `u` (1375).
- The bound left on `g`: 365 whatever `u` does.
- `do { } while (0)` between the two sets: 525. `u++; u--;`, or a use of `u` that folds to nothing in the step: 365.
- One local for the head's reads and the loop's end: 10, that local then has r4 in both places.
- `-O1 -freorder-blocks -fschedule-insns2`: 365 as well, but 220 where the other profile has 10.

What is controlled evidence and what is one function: each row changes one thing on one function and its copy. Hypothesis, not
read in the dumps: combine merges the load into the copy when the register is set once in the function, and leaves a register
set twice alone. The locals are levers for 2.96, not the original's C.

decomp-repair's rule `thumb_loop_tail_address_copied_from_own_local` makes the last step (365 -> 0).
