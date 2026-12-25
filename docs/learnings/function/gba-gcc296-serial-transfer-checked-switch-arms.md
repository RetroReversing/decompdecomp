---
title: A serial-transfer routine, 344 instructions: switch arms that test their own result keep a constant arm in place
kind: function
compiler: camelot-gcc GCC 2.96 -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a packet receiver with a three-state loop. Its head sets one
variable in a `switch` on the mode, by a call in three cases and by a constant in one, and tests it once after the switch. The target
keeps the constant behind the compare tree (`cmp r2, #1; beq; .. movs r4, #1; b JOIN`). `-O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
-freorder-blocks`; the game is GCC 3.0 code judged under 2.96 (gba-gcc-296-near-misses-are-gcc-30.md).

The source change, and the measured result before and after (scores, the judge used): 17551 (saved best) -> 0, recorded by the app for this
function and its copy. The isolated judge on typed C written from the target, first under a scratch GCC 3.0 `-O2`:

| step | GCC 3.0 | GCC 2.96 |
| --- | --- | --- |
| first typed draft, packets as a record with a `u8 tag[4]` | 12040 | 12370 |
| packets as `u8 *` with `*(s32 *)(p + 4)`: record tags are compared as one word | 9597 | 10072 |
| the received packet handled first in the loop, with the time-out after it: `if (ready()) { ..; continue; } wait();` | 4188 | 6797 |
| the state set to 0 before the time-out's store, so that it lives beside the global's address in `r4` and takes `r7` | 66 | 4401 |
| the stack locals declared in descending slot order | 0 | 4335 |
| the format-and-print callee returns a word (`ldrb r1` before `ldr r0`) | 0 | 3560 |
| the three arms that call test their own result: `ok = f(n); if (ok != 0) { goto start; } goto fail;` | 0 | 0 |

The rule for the last step, read in `ifcvt.c` and the dumps: `find_if_case_2` moves the taken arm above the branch when the block after the
switch postdominates the fall-through block. An arm that leaves by itself ends that. `jump2`'s cross jumping then merges its `cmp` and
branches back into the ones after the switch, so no code is added.

Failed experiments that would otherwise be repeated:

- `-O1` with `-O2`'s passes named (gba-gcc296-o2-passes-at-o1-keep-the-constant-arm.md) does not help: 4335. The pass counts the instructions of the
  fall-through block, here a lone compare and branch, so `BRANCH_COST` 0 does not stop it.
- All 120 orders of the cases: 4335.
- The same tests as `if (ok == 0) { goto fail; } goto start;`: the move is gone, but the block reordering leaves the arms' branches the other way round
  from the one after the switch, so they do not merge (650 with three arms, 3515 to 3540 with one or two).
- `-fno-gcse`, `-fno-strength-reduce`, `-fno-strict-aliasing`: no change under either compiler.

What is controlled evidence and what is one function: one function and its copy, each row measured on top of the one before. One checked arm is enough
(three scored the same); the tests in the arms are a lever for judging 3.0 code under 2.96, not proof of the original's C, which is exact under 3.0
with the plain `switch`. Rules: decomp-repair #5812, `thumb_direct_callee_returns_word` (4335 -> 3560) and `thumb_checked_switch_arms_goto_outcome` (3560 -> 0).
