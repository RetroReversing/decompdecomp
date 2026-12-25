---
title: GBA string drawer in ARM mode that clips each glyph (`addlt r5, r5, r2` then `blt` on one compare), 60 instructions
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -fno-thread-jumps -fno-gcse
evidence: verified
date: 2026-12-25
---

A loop over the bytes of a string: skip a character outside the font, look up its width, clip on the left (`x += width`) and on the right (leave
the loop), draw it once or twice for bold, `x += ` the drawer's result. The app recorded 3670 before, from drafts under agbcc_arm. Now the app
records 0, and the isolated judge gives 0 for its copy too. Plain typed C differs in 19 of 65 lines. Steps, in lines that differ:

- **An add the compiler will not reuse.** `add r1, r5, r2; addlt r5, r5, r2` is `x + w` computed twice. cse1 joins the two, and the cse after
  reload joins them again (`movlt r5, r1`). `o2 = x + (z >> 1); nx = o2 + w;` with `z` a value `& 1` hides them from cse1. An empty arm on the same test
  with a dead 64-bit assignment, between the adds, leaves a label there until after reload, where that cse forgets everything.
- **One compare for `addlt` and `blt`**, although `x` changes between them: every `if` tests a copy `ox = x + (z >> 1)`. (17 -> 11 with both.)
- **The loop's address in `r2`, not `r3`**: the byte read before it must live past it, so a dead `z4 = ((u32) tp & 1) | (cc & 1)` reads both.
  The same trick (`z3 = (u32) gp & 1` after `w = gp->width`) puts the width in `r2`. The zero is used in a later block, or combine deletes it early.
- **The width loaded after the compare**: `do { if (ox < left) { } } while (0);`, with `left` read into a local first. (11 -> 2.)
- **`mov r5, r0` before `ldr sl, [fp, #4]`**: the stack parameter is read as `*(volatile s32 *) &b` at the start and once more, dead, before the return.
- **`beq` straight to the second call**: the argument locals set again after the first call are no-ops to cse1, which deletes them, and cse2 then
  passes the originals. `zy = y & 1; a1 = y + (zy >> 1);` keeps each set. `do { f(a0, a1, a2, a3); a0 = x; } while (0);` keeps their order.

A comparison that hides labels reported 0 while one `beq` went to the wrong place (10 in the judge), so compare branch targets too.

Failed: a direct read of the parameter, `while (1)` with a `break` (the address is moved out of the loop), `-fno-cse-follow-jumps` with the last step
(37 lines), and later `x < left` tests on `x` itself (a second `cmp`). The dead values, copies and loop notes are scaffolding for 2.96. The game's source was probably
the plain loop, built with GCC 3.0.
