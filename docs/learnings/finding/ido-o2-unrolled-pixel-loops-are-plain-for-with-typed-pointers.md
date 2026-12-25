---
title: IDO -O2 unrolled pixel loops are plain for loops over typed pointer locals, with float locals for the fields
kind: finding
compiler: IDO 5.3 / 7.1 -O2 -mips2
evidence: observation
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 1553-instruction leaf that scales a texture's pixels by a colour: a `switch` on the format, an inner `switch` on the
bit depth, and one loop a case (seven loops). `ido-7.1` and `ido-5.3` score alike,
`-O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`. Every loop in the target is
`blez n`, `andi rem, n, 3; beqz`, a one-element loop, then a body of four elements (`addiu $v0, $v0, 4`, stores at
`-4..-1`): uopt's own unrolling of a counted `for`, not source. m2c drafts each as a remainder loop plus a four-copy
loop with dozens of `temp_*` locals; 39 attempts by seven agents kept that shape and stayed at 155592..155612.

The source change, and the measured result before and after (scores, the judge used):

The app's judge (linked bytes), one edit at a time:

- One `for (i = 0; i < n; i++)` a case, the body written once on `data[i]` / `((u16 *) data)[i]`: 155612 -> 72940.
- Typed pointer locals declared first and used in every loop, `u8 *p8 = data; u16 *p16 = (u16 *) data;`: the target's
  base and cursor registers in every loop. With the `|` written shifted term first,
  `p8[i] = ((s32) (max * (f32) ((p8[i] & 0xF0) >> 4)) << 4) | (p8[i] & 0xF);`, which also gives `mul.s max, x`: 39955.
- A float local for each converted field, the pixel read again for each one:
  `cr = (p16[i] & 0xF800) >> 11; cg = ...; cb = ...; p16[i] = (p16[i] & 1) | ((s32) (cr * r) << 11) | ...;`
  makes the 16-bit colour loop exact (27835). The two-field byte loop the same way, one statement a field,
  `cg = (p8[i] & 0xE) >> 1; p8[i] = (p8[i] & 0xF1) | ((s32) (max * cg) << 1);` twice: exact (15225). Which float local
  holds the field does not matter (`cg`, `cb` or a new one tie).

Saved at 13200, not matched: five loops have the target's instructions with other temporary numbers, and through
them another interleaving of the four unrolled copies.

Failed experiments that would otherwise be repeated:

- Any integer local for the pixel (read into it, result through it, or both; `s32`, `u32`, `u16`, `u8`), used in one
  loop or in all seven: 30195 at best, 50000+ usually. The loops that were exact stop being exact.
- For the single-field loops: 24 orders x 5 groupings of the `|`, 3500 cast and shift spellings of the direct
  statement, float locals holding the field, the product or both, locals declared in the loop's block, redundant
  `& 0xFF` masks (0 to 3 on each operand), a trailing `p8[i] = p8[i];`, `while` / `do` / `++i` / `*(p8 + i)` forms.
  None beat the direct statement; the loop's own spelling does not move its temporaries at all.
- The byte and halfword copy loops (`p8[i] = max * p8[i]`): the target converts into `$f0` and multiplies `max` first,
  which a float local gives (`cg = p8[i]; p8[i] = max * cg;`), but with the float temporaries one behind the target's.
- The C++ driver (`ido-7.1-ncc`) keeps the written operand order but removes the byte loops' counter: 41765.
  cfront (`ido-5.3-cxx`) was not tried.

What is controlled evidence and what is one function:

One function. The three steps are measured there under both IDO versions; nothing here is a controlled regression
test. The remaining numbering difference is unexplained.
