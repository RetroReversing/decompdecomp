---
title: GCC 2.96 at -O1 with -O2's passes named keeps a constant arm that -O2 moves above the compare
kind: finding
compiler: camelot-gcc (GCC 2.96) -O1 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks, with -O2's passes
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 116-instruction Thumb menu page with a loop in a
loop. The target tests a parameter (`cmp r0, #0; beq`), sets a saved high register to one of two constants, one arm in
line (`movs r0, #0x62; mov sl, r0`) and the other behind the epilogue, ending in `b` back. At `-O2 -freorder-blocks` the
right C was 2315: the first arm sits above the `cmp`, and everything after it is right but shifted. `-O1 -freorder-blocks`
was 4250.

The rule: `arm.h` defines Thumb's `BRANCH_COST` as `optimize > 1 ? 1 : 0`, and `ifcvt.c` (`find_if_case_1`) moves an arm
of at most that many instructions above the compare. So the `-O` level alone decides it: `-O1` plus the passes that
`toplev.c` turns on at `-O2` gives `-O2`'s code without the move:

`-O1 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -foptimize-sibling-calls -fcse-follow-jumps
-fcse-skip-blocks -fgcse -fexpensive-optimizations -fstrength-reduce -frerun-cse-after-loop -frerun-loop-opt
-fcaller-saves -fforce-mem -fschedule-insns -fschedule-insns2 -fregmove -fstrict-aliasing`

It is a stand-in: the game is probably GCC 3.0 at `-O2` (gba-gcc-296-near-misses-are-gcc-30).

The source change, and the measured result before and after (scores, the judge used): the app's judge, one function and its
copy at another address, both recorded as matched.

| Step | Score |
| --- | --- |
| the saved best, m2c's draft with literal addresses | 2645 |
| work-RAM calls as `extern s32 D_0300xxxx() __attribute__((long_call));`, the state as a global record pointer with named members, `for` loops | 2580 (isolated judge) |
| the `-1` store written between the three `0` stores (`a = 0; b = 0; d = -1; c = 0;`) | 410 with one arm in `do { } while (0)`, 2315 without |
| `-O2`'s passes at `-O1`, plain `if`/`else` | 0 |

Failed experiments that would otherwise be repeated: at `-O2`, nothing in the C kept the arm in place: `do { } while (0)` round
either or both arms, `break` out of a fence, `goto`, a second assignment in either arm, the constant through another local (all
410); a `switch` or the test turned round (1980). `-O1` with only the schedulers, `-fexpensive-optimizations`, `-fregmove` and
`-fstrict-aliasing` was 700.

What is controlled evidence and what is one function: the pass was read in the compiler's dumps (`-da`: the arm moves in
`.ce`) and its source; the profile is exact for one function and its copy. The GBA profile probe
(`consoles/gba/profile_probes.py`) now judges it when code follows the epilogue.
