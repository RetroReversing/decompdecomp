---
title: A select in a loop condition lets the loop rotate where && does not
kind: finding
compiler: KMC GCC 2.7.2 -O2 -mips3
evidence: observation
date: 2026-12-30
---

What the case looked like: an N64 racing game's gear limits (489 instructions, `-G0 -mips3 -mgp32 -mfp32 -O2`), loops
`while (i < n && DAMAGED(bits))` where the macro was `(!(status & F) && (damage & bits))`. The target tests at the top once
and again at the bottom of the loop; ours kept the test at the top and jumped back to it (`j` to the head).

The source change: the macro as `((status & F) ? 0 : (damage & bits))`, 15892 to 335 (`fast_judge`; the repair rule
`macro_flag_guarded_mask_ternary` makes it). `expand_end_loop` moves the test to the bottom only when it finds an exit
test in the loop's first 30 insns with no label before it, and the `&&` form puts a label there.

Moving one bound's first assignment as well gave 340. The rest went with one `do { } while (0)` around the ifs that adjust the loops' bounds; the app then recorded 0.

One function; the rule about the label and the 30 insns is from `stmt.c`.
