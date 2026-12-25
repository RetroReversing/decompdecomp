---
title: GCC 2.96 for GCC 3.0 code: a state pointer with several constant adds goes to lr, and gcse is needed off for it and on for the loops
kind: experiment
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: observation
date: 2026-12-25
---

A 352-instruction Thumb function of a game built by GCC 3.0: a three-way `if` that fills sprite attributes from a state struct
(three `s32` members past 0x3EC), then two four-deep copy loops over 8x8 tiles with a 0x78 row stride. Plain typed C is exact
under a scratch GCC 3.0 `-O2`. Under 2.96 it is not a match: 17837 as that C, 3540 to 4210 in the isolated judge at best.

What decides it, read in the `.lreg`, `.gcse` and `.loop` dumps:

- Register class. For `add rD, g, #1012` (a multiple of 4 up to 1020, constraint `M`) regclass charges LO_REGS 2 and STACK_REG
  nothing. A register plus register add and the load that sets `g` charge STACK_REG 2 each. With five such constant adds `g`
  costs LO_REGS 10 against STACK_REG 4, so it takes `lr` or `ip`; the target has it in `r5`. On a tie it gets the low register.
- `*(volatile s32 *)((u8 *)g + off)` with `off` set once charges STACK_REG instead and ties it. Written straight into the
  expression, the address stays in the load (`ldr r3, [r5, r1]`). Through a pointer local, with the other member read into a
  local in between, it is the target's `add r3, r5, r1; ldr r2, [r0]; ldr r3, [r3]`, and reload rebuilds the constant in each arm.
- That pointer form needs `-fno-gcse`: gcse's constant propagation puts 1012 back into the add (`CONST-PROP: Replacing reg`).
- The copy loops need gcse on. The copies its partial redundancy elimination leaves of `i * 8` and `j * 4` give those induction
  variables benefit 3; loop.c then steps them (`str r3, [sp, #4]` after `add r3, #8`). Without the copies the benefit is 2, net 0
  ("not worth while"), and they are computed again with `lsl`.

Best honest forms, in the isolated judge:

| Form | Flags added | Score |
| --- | --- | --- |
| word index local, `((s32 *)g)[idx]` | `-fno-rerun-loop-opt` | 4210 |
| byte offset local through a pointer local | `-fno-gcse -fno-rerun-loop-opt` | 3735 |
| the same after library repairs (500 children judged) | the same | 3540 |

What also moved it the right way:

- `volatile` on the counter and the used-tiles member: the second arm reads the counter again, as the target does.
- `-fno-rerun-loop-opt`: otherwise the reduced address is stepped a second time.
- `sx = width; sx *= sy;` before the inner loop, with `sx` set again inside it: a local set more than once is no induction
  variable, so the product stays a `mul` in the loop.

No gain: every single `-f` flag, `-freduce-all-givs`, `-fmove-all-movables`, about 30 spellings of the row product, the offset as
`(u8 *)&g->base - (u8 *)g` (folded, or kept in a stack slot), short and unsigned offsets, a `const` or `register` offset.

Hiding the constant from gcse behind a second local (`at = 0x10; off = at + 0x3E4;`) keeps gcse on and fixes all the arms. That
local exists only to defeat the compiler, so it was not submitted, and it should not become a repair. The loops still differed.
