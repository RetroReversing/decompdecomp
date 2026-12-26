---
title: old_agbcc, a dead bit 16 test in a handle resolve needs the shared constants in locals
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

GBA functions, old_agbcc -mthumb-interwork -O2, near misses with register rows only. The draft resolves a handle with
`ldrh r3, [r0]; adds r0, r3, r2`, the target with `ldrh r0, [r0]; adds r0, r0, r2`. The never-true test
`if ((u16)o & 0x10000) o = 0;` between the load and the add gives the target's load, but the score gets far worse
(20 -> 2560 and 60 -> 6025), whatever the test's body stores, so a search that keeps only improvements drops it.

The rule: the test puts a label inside the resolve's arm. cse then no longer follows the branch round that arm, so a
constant or symbol address used on both sides of the resolve (a table's base, `&global`, a zero passed as a stack
argument) is loaded a second time, or gcse makes one register of it for the whole function and moves everything else.
Give each of them one local, assigned where the target loads it, together with the test.

The source change, and the measured result before and after (scores, the judge used):

- Twin menu selectors, 115 and 111 instructions, 20 to 0 in the app. The test and `t = (u32)table;` used by both
  index sums: 2080, with every register of the selector right. The target's `movs r2, #0; mov ip, r2` for a value kept
  in `ip`: set it through a local that is used again later, with a dead test (`m = 0; if ((u16)w & 0x10000) m = w;
  next = m;`): 475. The rest was one-shot scopes: 0.
- A 186-instruction stage loader, 60 to 0 in the isolated judge. The test and four locals (the zero, two symbol
  addresses used on both sides, and a third first loaded after the resolve): 970. Its inlined caller written open (so
  that the third is assigned after the resolve), some scopes, and a dead test that keeps the third alive over a block:
  140. `fence_solver.py` then found the scopes of three statements at once.
- A 162-instruction object update, 315 to 0 in the app. The target copies the resolved handle twice
  (`mov sb, r1; mov r5, sb`) and never reads `sb` again: `h = r; <dead test of h>; c = h;` and a dead test of `h` near
  the end that keeps it alive: 20. The last two rows were the register of a reload (`movs r1, #0x29` for `r2`): a dead
  test of the bank's base just before that statement, so the base is still live there: 0.

Reload hands out its registers round robin over all those the function ever spills, so one reload more or less, or a
value still live at one of them, changes the register of every later one. A row like that is fixed before the place where
it shows.

How the last scopes were found: a random search over the depth of `do { } while (0)` and never-true tests at every
statement together went from 475 to 0 in some 130 compiles, three runs out of three. `fence_solver.py` tries only the
scopes, which was enough for the stage loader. Neither got anywhere from the drafts without the locals (20 and 60 stayed
after 450 to 900 compiles).

Failed experiments that would otherwise be repeated:

- Other ways to keep the load apart from the add, all still 20: a value of its own, `o -= -base`, a scope round either
  statement, and adding `o & 0x10000` to another variable (combine makes it a no-op, then merges the load all the same).

What is controlled evidence and what is one function:

Four functions, three of them exact in the app. That cse stops at the label is read from the `.cse`, `.combine` and
`.greg` dumps and from the locals undoing the damage; the rotation is read from `reload1.c`. The tests and scopes are
scaffolding that makes the bytes come out, not a guess at the original source.

The library makes these steps now (decomp-repair #6452, #6642). From one such function's near miss, the app's judge after
each: 20, `resolve_dead_test_shared_addresses` 2080, `static_helper_opened` with the helper's locals at the function's top
2080, rule `thumb_arm_constant_kept_by_dead_test_next` 475 (`m = 0; if ((u16)w & 0x10000) m = w; x = m;` in the arm that
sets `x = 0`, where `m` is the flag mask's word further down), `fence_solver.py` 0. With the zero's word instead of the
mask's: 485, then 10, the constant in `r3` for the target's `r2`. An annealing search over fences and never-true tests
without that rule stopped at 375.
