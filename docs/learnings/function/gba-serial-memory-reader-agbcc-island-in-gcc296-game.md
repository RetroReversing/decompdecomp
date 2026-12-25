---
title: a serial memory reader left at 3880 by GCC 2.96 is agbcc: r0 scratch values name the compiler
kind: function
compiler: agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-25
---

A 78-instruction GBA function that selects a serial memory, sends one, two or three address bytes by the chip's size,
reads `n` bytes in a loop and deselects it, and its duplicate 0x80000 further on. Both were kept at 3880 under
camelot-gcc (GCC 2.96) `-O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi`, the profile most of that game was built with.

**The sign.** The target builds its scratch values in `r0` (`ldr r0; ldr r1, [r0]; movs r0, #0x80; lsls r0, r0, #2; cmp r1,
r0`) where GCC 2.96 gives `r3` and `r2`, and nothing is scheduled. That is agbcc, the reverse of
`gba-r3-first-is-gcc-296-not-agbcc.md`: one game holds both, so read each function's registers and don't take the
game's profile.

**The draft's score does not tell them apart.** m2c's draft scored 3880 under GCC 2.96 and 3805 under agbcc: its own
faults hide the compiler. The corrected C scored 905 under GCC 2.96, 2740 with `-freorder-blocks`, and 0 under agbcc.
It is 0 under old_agbcc too, so this function does not say which of those two built it.

**From the draft, under agbcc, the library does it alone** (isolated judge, `prove_chain.py --families all`):

| step | family | score |
| --- | --- | --- |
| m2c's draft | | 3805 |
| the address parameter is `u32`, not `u8` (it is shifted right by 8 and 16) | `narrow_widening` | 360 |
| the loop's guard tests the zeroed counter, `i < n`, not `n > 0` | `zeroed_counter_unsigned_guard` | 10 |
| the pointer parameter is stepped itself, with no copy | `parameter_copy_drop` | 0 |

By hand it was 0 with a `for` and plain `if`/`else` arms. There the one-byte arm's last call must be written once, after
the inner `if`/`else` that picks the command: written in both of its arms, agbcc also merges the command's `bl` and drops one
(210).

The app's judge recorded 0 for both functions, each applied from an exact `compiler_experiments` trial.
