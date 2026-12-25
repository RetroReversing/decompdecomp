---
title: GCC 3.0 code judged under GCC 2.96: a call's pool literal loaded in argument order comes from a head local or a static inline
kind: finding
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the functions looked like and the exact compiler and flags: Thumb wrappers of 18 to 40 instructions in a game built by
GCC 3.0 (gba-gcc-296-near-misses-are-gcc-30.md) that make a call with literals from the pool. The target stores the stack
arguments through `r3` first and loads the literals last (`str r3, [sp, #4]; ldr r2, =K; ldr r3, =L; bl`), or sets `r2` before
`ldr r3, =K`. Written in the call, 2.96 loads the literal first.

The rule: calls.c puts a costly constant (a pool literal) in a register of its own before it stores the stack arguments, and
2.96 does not move it back inside the same basic block; 3.0 does. Two sources avoid that register:

- a function with an earlier block (`if (flag == 0) dst += K;` before the call): the literal in a local set at the head. It is
  then in another block, and cprop writes it into the argument's own load;
- a function with no other block: the call made through a `static inline` that takes the literal as a parameter. The inliner
  substitutes the constant into the argument's own load. The constants that go on the stack stay literals inside the inline:
  passed as parameters too they take registers and the difference stays.

The source change, and the measured result before and after (the isolated judge; the app recorded 0 for each function):

| function | source | before | after |
| --- | --- | --- | --- |
| block copier, six arguments | inline with the two stack constants inside | 635 | 0 |
| the same call in both arms of an `if` | one inline per arm | 920 | 0 |
| reader with a fourth-argument literal | forwarding inline of four parameters | 200 | 0 |
| buffer clear, then a text copy | a forwarding inline for each call, the shared address in a local | 120 | 0 |

decomp-repair has the rules `thumb_pool_literal_argument_head_local`, `thumb_pool_literals_stack_call_inline` and
`thumb_pool_literal_fourth_argument_forwarded`.

The frame address of gba-gcc296-frame-address-priority-of-gcc30.md inside a loop: stepping the pointer in the loop's body does
nothing. The `for` has to be its guard and a do-while, with `p = &e; p++; p--;` between the two. A record counter went 50 -> 0
and a row copier with a stack buffer matched the same way (`thumb_loop_frame_address_known_to_registers`).

Failed experiments that would otherwise be repeated:

- Locals for the literals in a function with a single block: no change.
- The clear and copy pair with only the second call forwarded: 60. With the shared address also passed as a literal instead of
  a local: 810.
- For the record counter, 12,096 generated spellings of the loop, the test and the record without the pointer steps: none exact.

What is controlled evidence and what is one function: each row is one function and its copy elsewhere in the same game; the
sources are levers for judging 3.0 code under 2.96, not evidence of how the original was written.
