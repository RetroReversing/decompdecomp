---
title: GCC 2.96, a clamp's constant copied from its compare, and a two-word header through a cursor (GBA)
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks -fno-gcse -fno-cse-skip-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 112-instruction Thumb function that writes a size
and a block count, then compresses a save in 0x2000-byte blocks through a work-RAM routine, each block behind two big-endian words. The
game was built by GCC 3.0 (docs/learnings/finding/gba-gcc-296-near-misses-are-gcc-30.md). Saved best 7555.

The source change, and the measured result before and after (isolated judge; the app records the function and its copy matched):

| C | 3.0 `-O2` | 2.96, flags above |
| --- | --- | --- |
| typed C, the buffer's address a number | 2160 | not judged |
| the same with the buffer as a symbol, the work-RAM callee an `extern s32` long call | 550 | not judged |
| `total` and `left` set before the cursor is copied back to the pointer | 0 | 1905 |
| second header word stored through the pointer, `w++; w--;` after the first | 0 | 20 |
| the clamp's limit in the local that later holds the block's address | 0 | 0 |

The bytes are `*p = v >> 24; *++p = v >> 16; ..`: with `*p++` the last step lands before the next call.

The flags: the target copies the clamp's constant from the compare (`movs r2, #0x80; lsls r2, r2, #6; adds r4, r7, #0; cmp r7, r2;
ble; adds r4, r2, #0`). In 3.0 that is reload_cse_regs. 2.96 looks a constant up there with `VOIDmode` and never finds it, so the
copy has to survive from cse: `-fno-gcse` stops the constant being propagated into the arm, and `-fno-cse-skip-blocks` stops a
later use sharing it, which makes loop.c move it out of the loop. Without either flag 1590, with `-fno-gcse` alone 3580 (the
C before the last two rows).

Failed experiments that would otherwise be repeated:

- A limit local of its own, or one that then takes the call's length: 20, the limit in r3. The block address is a third argument, so its
  local prefers r2.
- `w++; w--;` with the second word still stored by `*w++`: 1905. `do { } while (0)` around either store: 1365.
- Without the flags, eight orders and spellings of the header and the limit all score 1590.

decomp-repair's rules `thumb_two_word_header_cursor_known_to_registers` and `thumb_loop_clamp_limit_in_later_pointer_local`
(#5779) make the last two edits: 1905 -> 20 -> 0.

What is controlled evidence and what is one function: the table's last two rows and the flags were varied alone on one function. The
steps and the shared local are levers for 2.96, not the original's C. The `VOIDmode` lookup was read in both compilers' sources.
