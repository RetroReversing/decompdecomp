---
title: a GBA screen and palette set-up whose literals go to fixed addresses, constant in r2 and address in r3 (GCC 2.96)
kind: function
compiler: camelot-gcc -O2 -fno-strength-reduce -freorder-blocks -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: 188 Thumb instructions. A display register is cleared, two
palettes are zeroed by countdown loops, 16 colours are stored one by one, one palette is copied to the other, and a mode word is
written. The saved best was m2c's draft, 8675 under the project's `-O2`.

The source change, and the measured result before and after (scores; isolated judge, then the app recorded 0 for the function and,
by itself, for its copy in the other half of the cartridge):

| source | 2.96, profile above | scratch GCC 3.0 `-O2` |
| --- | --- | --- |
| typed C, colours as `PAL[k] = K;`, one counter for all three loops | 8830 | 275 |
| the two clearing loops with a counter of their own | 8635 | 200 |
| the same with the callees declared, all `void` | 8695 | 0 |
| the colours through a stepped `vu16 *` (`cur++; *cur = K;`), callees undeclared | 7325 | 220 |
| the copy loop's byte offset as a second counter, callees declared | 6180 | 720 |
| literals stored through one-member records, and `p = G; p += K; H = p;` for `H = G + K;` | 0 | 9820 |

- `*(vu16 *)0x04000004 = 0;` gives the address r2 and the constant r3 under 2.96, the other way round under 3.0. `Half h; h.v = 0;
  *(Half *)0x04000004 = h;` gives 2.96 the target's registers; the same with a word record for `ldr r2, =0x1444; str r2, [r3]`.
- Where a cursor starts at a fixed address and is stored through at once, the record's constant is set before the cursor.
- A wrong order near the top moves the literal pool, because a halfword constant's load has a short reach. So the five sites
  go together: the first store alone takes 6180 to 960, each of the others alone only to between 5925 and 6165.
- With every palette access volatile the first row is 2175 under 3.0: the copy loop then no longer reads `[r2, r4]`.

Failed experiments that would otherwise be repeated:

- From the exact source: the first record store inside `do { } while (0)` is 6080 (the plain store there 6020), and the call that
  clears the work area inside one is 5930.
- A `static inline` setter with a `u16` parameter: registers unchanged, and the zero can become a `movs`.
- Plain `-O2 -freorder-blocks` from the exact source: 700. It reduces the copy loop, so the function needs `-fno-strength-reduce` here.
- `-fno-gcse`, `-fno-strict-aliasing`, `-fno-regmove`, `-fno-schedule-insns`, `-fno-force-mem`, each added to `-O2
  -freorder-blocks` on the second row's source: all 10940, no change.

decomp-repair: `thumb_fixed_address_literal_stores_through_records` (#5737) makes the last step in one child, and takes m2c's draft from 7475
to 2585. m2c's chain of stepped temporaries as one cursor (2585 -> 1075) is on the repair list.

What is controlled evidence and what is one function: the table is one function's sources in order. The records, the volatile cursor and the
second counter are levers for GCC 2.96, not the original's C: plain typed C is exact under GCC 3.0, and the game is probably built with it
([gba-gcc-296-near-misses-are-gcc-30](../finding/gba-gcc-296-near-misses-are-gcc-30.md)).
