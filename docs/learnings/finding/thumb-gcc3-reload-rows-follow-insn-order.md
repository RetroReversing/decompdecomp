---
title: Thumb GCC 3.0 register rows left in a large switch follow the order of the source (reload round robin)
kind: finding
compiler: gcc-3.0-gba -Os -mthumb
evidence: observation
date: 2026-12-26
---

One function (a 384-instruction GBA printf, `gcc-3.0-gba -Os -mthumb -mthumb-interwork -mcpu=arm7tdmi`, the app's
judge). With every opcode right, the last rows were only which of r1/r2/r3 held a constant or an address. GCC 3.0
gives those reload registers out in turn, in instruction order (`-dg`, "Reloads for insn"), so the rows move with
the order of the code, not with declarations. In the order that closed them:

- the loop's large `else` arm written after the function's `return` (`goto percent; ... goto next;`), so the
  loop's bottom test is allocated before the arm (only helps together with the rest);
- `if (c) pad = '0'; else pad = ' ';` through a block-local `s32`: 850 -> 70 (a conditional expression: no change);
- the arms of a signed/unsigned formatter call exchanged with the test negated: 70 -> 30;
- two neighbouring `switch` arms exchanged (`case 's':` before `case 'c':`): 30 -> 0.

Also in this function: one local reused for a padding count and a digit count took 3715 -> 845; a `u32 *` argument
cursor instead of `va_list` took 10955 -> 3545.

Failed: statement order at the arm's head, loop forms (`while`, `for`, `do`), prototypes, declaration order.

The plain `if`/`else` form of the loop scores 225 with the three later edits in.
