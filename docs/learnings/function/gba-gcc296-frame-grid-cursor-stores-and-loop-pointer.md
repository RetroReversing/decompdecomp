---
title: GCC 2.96, a local array filled with constants through sp: the first element needs a cursor that steps (GBA)
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 122-instruction GBA menu page (`camelot-gcc -O2
-mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks`) that fills `s32 s[8]` with four x, y pairs and walks it in a loop. The
target stores every element as `str r3, [sp, #K]`, equal values in pairs, then `add r3, sp, #8; movs r7, #0; mov r8, r3`. GCC 2.96 made
`add r4, sp, #8` before the first store, stored through `r4`, and copied it to `r8` after the calls. That live `r4` also turned round
the two stack arguments of two earlier calls (`str r4, [sp]; str r3, [sp, #4]`).

The rule, read in the compiler's dumps (`-da`) and `local-alloc.c`: each element's address is a pseudo-register, and combine folds
one into its store only when nothing else uses it. The first element's address is also the loop's start, so CSE shares it. A cursor
that is stepped afterwards gives its first value one use, and leaves the loop's pointer a set of its own. That set gets a
`REG_EQUAL` note when CSE has seen the same frame address before, and `update_equiv_regs` doubles the live length of a register set
with such a note: the pointer then ranks below the counter and takes the high register, as in the target.

The source change, and the measured result before and after (the isolated judge). The app's extent for this function lacks its last
14 instructions, an arm placed after the epilogue and filed as a function of its own, so 1400 is the floor here: every row left is
the candidate's own tail. The match itself is not recorded; it waits for the two pieces to be joined.

| Step | Score |
| --- | --- |
| typed source, `s[0] = 0x14; ... s[7] = 0x80;` | 3360-3495 |
| equal values chained, `s[0].x = s[2].x = 0x14;` | 2965 |
| the arm's two constants the other way round (`d = 10; c = 15;`) | 2905 |
| `*(s + 4) = ..` for the subscripts (a subscript goes through the array's base register) | 2105, or 2300 with `p = s;` |
| the first column through a cursor, `q = s; *q = *(s + 4) = 0x14; q += 2; *q = *(s + 6) = 0x7B;`, and a loop pointer | 1460 |
| `for (i = 0, p = s; ..)` for `p = s; for (i = 0; ..)` | 1400 |

decomp-repair #5726, `thumb_frame_pair_grid_cursor_stores`, does it from the eight plain stores in one child: 3495 -> 1400.

Failed experiments that would otherwise be repeated: `do { } while (0)` round the stores (2951 and up; with
`-fno-rerun-cse-after-loop` the stores are right but the loop pointer takes a low register and `y` is spilled, 4213); whole-point
copies `Pt q = s[i];` (4537 and up); a record or wrapped array (2905, no change); `p = s;` before the stores (5607).

What is controlled evidence and what is one function: the steps were each judged on one function. The register ranking is from its
dumps under two shapes. Whether the game's own compiler (probably GCC 3.0) needs the cursor was not tested.
