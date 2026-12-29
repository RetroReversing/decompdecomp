---
title: agbcc keeps two identical arm tails when a deleted call leaves its barrier above the join
kind: finding
compiler: agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-28
---

What the function (or case) looked like and the exact compiler and flags:

A void GBA function, `agbcc -mthumb-interwork -O2`. Both arms of an `if`/`else` end in the same instruction and the
target keeps both: `subs r0, r0, r1; lsls r6, r0, #8; b JOIN; L: ldr r0, [r5, #0x14]; lsls r6, r0, #8; JOIN:`. Compiled C
gives `subs r0, r0, r1; b M; L: ldr r0, [r5, #0x14]; M: lsls r6, r0, #8`: cross-jumping merges the shift. The saved best
(10) avoids the merge only by giving the first shift another source register (`subs r6, r0, r1; lsls r6, r6, #8`).

Why the tail merges, and what stops it (read in `jump.c`, `find_cross_jump`):

- For a jump to the join one equal instruction before both ends is enough (`minimum` is 1). Notes and labels above the
  join are skipped on the fall-through side, and registers are compared after allocation, so the C spelling of an equal
  shift does not matter.
- It stops at anything else between the instruction and the end of its arm: a `USE`, a volatile or old-style `asm`, or
  a **BARRIER left above the join**. In a function that returns a value the `USE` of the return register does it, which
  is why `return 0;` twice stays twice. A void function has none.
- `combine` can leave such a `USE` too: a test right after the join that it folds to a constant (a value from a 3-bit field
  tested against a bit it cannot have) goes, and the `USE` of the tested register stays above the join. Both tails were
  kept that way in the same function (score 0), but the arm it guards can never run, so it is scaffolding as well.
- A never-true call that does not return, as the last statement of the second arm, leaves such a barrier: flow deletes
  the call into notes, combine makes the branch round it an unconditional jump to the join, jump2 deletes that jump,
  and the notes keep the call's barrier from going with it (`.combine`, `.jump2` dumps). It is the mechanism of
  `agbcc-dead-noreturn-call-keeps-beq-on-b.md` with another symptom.

The source change, and the measured result before and after (standalone judge, not submitted to the app):

| last statement of the second arm | score |
| --- | --- |
| `x = field << 8;` (first arm `x = (field - half) << 8;`) | 120, one shift merged |
| the same, then `if ((u16)field & 0x20000) ((DeadEnd *)0)();` | 0 |
| the same dead call at the end of the first arm instead | still merged (local compile) |
| the same, then `asm("");` | the target's instructions (local compile; the judge refuses asm) |

`DeadEnd` is `typedef const volatile` of `u32 (void)`. This is scaffolding: it shows the bytes are reachable and where
the difference is, not what the source said. The function was left open for want of an honest form.

Failed experiments that would otherwise be repeated:

- About 60,000 generated spellings compiled locally with agbcc: ternaries, switches, `do`/`for`/`while` with breaks, gotos,
  inline helpers returning the value, a record or a union, 24.8 bit fields, pointers to the result, `long long` shifts,
  tests on the result's low byte. None kept both shifts from r0.
- `-O1`, `-O3`, `-Os`, `-g` and every `-f`/`-fno-` flag of the compiler, one at a time: none reaches 0.
- An unused `const` call without the `volatile`, or a declared `__attribute__((const))` function: still merged.

What is controlled evidence and what is one function: the pass was read in agbcc's source and the barrier in the dumps;
the shape is one function.
