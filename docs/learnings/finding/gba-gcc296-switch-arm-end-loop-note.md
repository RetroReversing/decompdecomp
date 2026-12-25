---
title: GCC 2.96, a switch arm behind the epilogue: saved-register copies first and r0 last need a loop note before the arm's jump (GBA)
kind: finding
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 144-instruction Thumb panel drawer, one call and
then a three-way `switch` on a member of a pointer global. Its arms are runs of calls laid out behind the epilogue, and two
of them share their last instructions. Typed C had every instruction, with order rows inside the arms only:
- `adds r2, r5, #0; ldr r0, =A; ldr r1, =B; bl f` in the target, the `adds r2` last in ours (the same call above the `switch`
  has it last in the target too);
- `ldr r4, =D; movs r0, #0x12; bl` against r0 first;
- `movs r1, #0x54; adds r3, #0x96; movs r2, #0xf; movs r0, #0x78; bl` at the arm's end against r0 first, so the equal ends of the two
  arms were merged one instruction from the call instead of three.

The rule: the second scheduler breaks a tie by the number of later insns that depend on each one. `sched_analyze_insn`
(haifa-sched.c) makes an insn that follows a loop note depend on every register set or read before it in the block. When
that insn is the arm's jump, each copy of a saved register, each load of one and each argument the last call clobbers gets one
dependent more and goes first; r0, which the call sets, gets none and goes last.

The source change, and the measured result before and after (scores, the judge used): the isolated judge, then the app
recorded 0 for the function and its copy at another address.

| C | score |
| --- | --- |
| typed source: the work-RAM callee an `extern s32` long call, data by symbol, a real `switch` | 2470 |
| `do { } while (0);` between each arm's last call and its `break;` | 360 |
| and the switched global read through `at = &G;`, set just before the `switch` | 0 |

With the notes in, one arm loaded the global's address again (`ldr r3, =G; ldr r3, [r3]`) where the target reads through r6: the
local for the address closes that. Set at its declaration, above the first call, it is 215.

A second drawer of the game had been matched with a byte cast on one call argument in two arms
(gba-gcc296-panel-drawer-work-ram-calls-and-first-loaded-colour). With the argument written plainly it is 140, and 0 with
the empty loops instead of the casts, so the cast was a stand-in for the same thing.

decomp-repair #5722 has both edits as rules: `thumb_switch_arm_call_empty_loop` and `thumb_switch_global_address_local`.

Failed experiments that would otherwise be repeated:
- Return types of the six callees in every combination, literals for the four data symbols, inline helpers for the repeated calls: no better
  than 2470. Shared tails by `goto` with the row or the record in a local: 2080 at best.
- The whole arm in one `do { .. } while (0)` with the `break;` after it: 2535. Fences round single calls inside the arms: 1390 at best.
  `while (1) { break; }` in place of the empty loop gives the same bytes.
- One arm at a time: 3635, 3170 and 2470 for the first, second and third.
- The typed source without the notes under a scratch GCC 3.0 `-O2`: 6085, the arms laid out in another order.

What is controlled evidence and what is one function: the dependence counts were read in cc1's `-da -fsched-verbose=5` dump of the
source without the notes, and the rule in the compiler's source. The two functions share one game. The empty loops are a lever for this
compiler, scaffolding and not the original's C.
