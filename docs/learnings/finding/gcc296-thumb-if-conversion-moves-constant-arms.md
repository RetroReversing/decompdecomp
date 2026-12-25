---
title: GCC 2.96 moves a one-instruction arm above the branch on Thumb, GCC 3.0 does not
kind: finding
compiler: camelot-gcc GCC 2.96 -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: two constants picked by a test. The target keeps both arms behind the branch (`cmp r3, #0x17; beq; movs r0, #0x18; b; movs r0, #0x17; b`).
2.96 sets the constant first (`movs r0, #0x18; cmp; beq`), or makes a flag of two constants one apart (`eors; rsbs; orrs; lsrs #0x1f; adds`).

The pass is `ifcvt.c`. `find_if_case_1` and `find_if_case_2` move an arm of one instruction to before the jump when its
register is dead on the other path. Both compilers have the code, but `find_if_header` runs it only when
`! HAVE_conditional_execution || reload_completed`. GCC 3.0's `arm.md` has a `define_cond_exec` and 2.96's has none, so 3.0
waits until after reload, then wants predicated instructions, which Thumb lacks. Its dumps say "0 IF blocks converted" where 2.96 converted 6.

The source change, and the measured result before and after (scores, the judge used): what stops 2.96 for each arm, read from the source and then tried:

- `find_if_case_1` needs the taken arm to stand right after the fall-through arm, and `find_if_case_2` needs the taken arm to
  have one predecessor. A test of two parts (`a || b`) whose arm is behind a label further on fails both: 7895 -> 5195 for four such cases.
- Both need the fall-through block to hold one instruction (`count_bb_insns (then_bb) > BRANCH_COST`), so a copy of the statement
  after the join in that arm stops them. Cross jumping in `jump2` merges the copies again and no code is added: 7795 -> 60.
- The copy merges only when sched2 has not mixed the constant into it (`do { ... } while (0)` round the copy) and when its own
  load of the record is not shared with the test's (read the global through a `volatile` view).

Failed experiments that would otherwise be repeated: `do { n = K; } while (0)` round the arms, ternaries, inline functions that return the constant, and `-fno-gcse` gained 90 at
most. The judge gave no score to a candidate with an empty `asm` in the arm. A second variable copied in every arm was worse (10765).

What is controlled evidence and what is one function: the source reading and the dumps are of both compilers on the same C. The scores are one function's. The levers are for judging 3.0
code under 2.96: the plain `if`/`else` is exact under 3.0. Rule: decomp-repair `thumb_switch_constant_arms_carry_tail`.
