---
title: A global pointer re-read in a loop's bound, loaded into r2 and copied to r7 before the loop (GCC 2.96, GBA)
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 42-instruction Thumb function that counts and sums a callee's results other than -1 over a table whose count is a
field behind a global pointer. The target loads the global's address with `ldr r2, [pc, #..]`, tests the bound, and only then
copies it, `adds r7, r2, #0`, just before the loop; the loop re-reads the pointer with `ldr r3, [r7]; ldr r3, [r3, #0x20]`.
The saved best loaded the address straight into `r7`: one missing `adds`, and a pool load into another register.

The source change, and the measured result before and after (scores, the judge used):

The best held the address in a local, `gp = (u8 **) 0x...;`, read as `*(s32 *) (*gp + 0x20)` in a guarded `do`/`while`. Written as
a global by name, `extern Table *G;` and `for (i = 0; i < G->count; i++)`, 365 -> 0 (isolated judge). The same C with the callee
renamed is exact on the function's duplicate elsewhere in the ROM.

The library reaches it alone: decomp-repair `single_use_inline` on the saved best, 365 -> 0 in one step (`prove_chain.py
--families all`). No new repair was needed.

Failed experiments that would otherwise be repeated:

On the best with the local, `-freorder-blocks` changes nothing (365), nor does `-O3` (365); `-Os` 420, `-O1` 940.

What is controlled evidence and what is one function:

Verified on one function and its duplicate. Hypothesis, not read in the dumps: each read by name loads the address into
a register of its own, and the loop pass hoists the loop's one as a copy, where a local for the address is one register throughout.
