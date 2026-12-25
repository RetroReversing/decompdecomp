---
title: The last call's argument picked by three arms into a local of its own, two of them behind the epilogue (GCC 2.96, GBA)
kind: function
compiler: camelot-gcc (GCC 2.96) -O1 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks, with -O2's passes
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 66-instruction Thumb scroll bar drawer. It draws the
track, works out the thumb's position (the start, the end, or the start plus a scaled quotient) and draws it with its last
call. The target makes the call's argument in each arm, `adds r2, r6, r3` in line and `mov r2, r8; b CALL; adds r2, r6, #0; b
CALL` after `bx r0`. The flags are the stand-in profile of `gba-gcc296-o2-passes-at-o1-keep-the-constant-arm.md`.

The source change, and the measured result before and after (scores, the judge used): the saved best updated the start position in
place, `if (a != 0) { if (a == b) { pos = end; } else { pos += X; } } f(.., pos, ..);`.

| Source (isolated judge) | `-O2 -freorder-blocks` | `-O2`'s passes at `-O1` | GCC 3.0 `-O2` |
| --- | --- | --- | --- |
| saved best | 860 | 860 | 860 |
| the start position declared before the end | 440 | 440 | not run |
| the position in a local `x`, end declared first, `if (a == 0) x = pos; else if (a == b) x = end; else x = pos + X;` | 1040 | 610 | 610 |
| both | 710 | 0 | 0 |
| both, with nested tests, `if (a != 0) { if (a != b) .. else .. } else x = pos;` | 440 | 440 | 0 |

- A position updated in place is also an argument of the first call, so it stays in one saved register and is copied to `r2` once,
  after the arms. A local that dies at the last call takes `r2` in each arm.
- `end = arg2 + arg3 - K` declared after `pos = arg2 + K2` lets the sum reuse the parameter's register.
- The order of the arms matters under 2.96 only. Under GCC 3.0 both orders are exact.

The app recorded the function and its copy at another address as matched. In the copy the division is written as a call of the
game's own second division routine: the running app still tied `/` to the first copy of libgcc (score 10, one `bl`), though
`main`'s judge already gives 0 for `/`.

decomp-repair's rule `thumb_arm_updated_position_last_argument_picked` (#5730) makes the edit: 860 -> 440 with `statement_slide`,
then 0.

Failed experiments that would otherwise be repeated:

- The parameter itself stepped into the end (`arg2 += arg3; arg2 -= K;`): 1381 or more.
- `prove_chain.py --families all` without the new rule stopped at 410, with fences round the clamp.

What is controlled evidence and what is one function: each row is one edit on one function; its copy is the same code. Why the
registers fall that way is read from the output, not from the compiler's dumps.
