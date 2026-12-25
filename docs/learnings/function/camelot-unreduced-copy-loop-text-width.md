---
title: a copy loop with one stepped pointer and one index, then a text-width scan, is -fno-strength-reduce -freorder-blocks (GCC 2.96, Thumb)
kind: function
compiler: camelot-gcc (GCC 2.96) -O2 -fno-strength-reduce -freorder-blocks -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: 62 Thumb instructions that copy a string into a
record's buffer, end it with a zero and add up character widths until a limit. Two signs in the target:

- The copy loop reads through an index and stores through a stepped pointer: `ldrb r3, [r4, r2]; strb r3, [r1]; ldr r3,
  [sp]; adds r2, #1; adds r1, #1; cmp r2, r3; blt`. Plain `-O2` steps both pointers and keeps the counter as a third
  register (`adds r0, r4, #0` before the loop), whatever the C says.
- The scan's last block (`adds r6, r3, #0; adds r5, #1; b LOOP`) sits behind the epilogue: `-freorder-blocks`.

The source change, and the measured result before and after (scores, the judge used): isolated judge, then the app's
`compiler_experiments` trial (EXACT) applied to the function alone; the app recorded 0 for it and for its byte-identical
copy in the ROM's second half. The same saved C under four profiles:

| C | `-O2` | `-freorder-blocks` | `-fno-strength-reduce` | both |
|---|---|---|---|---|
| saved best | 885 | 555 | 530 | 190 |
| the pointer read directly for the first use, `p = G + 0x96`, no shared `base` local | 825 | 495 | 470 | 130 |
| and the ending zero stored in a record's array member, `((R *) base)->e[i] = 0` | 705 | 375 | 340 | 0 |

The member gives `adds r2, r2, r1; strb r3, [r0, r2]` (index plus offset, then the base); `base[0x460 + i]`,
`base[i + 0x460]` and integer casts of either order all add the base first. The library's `normalized_phase_chain` makes
the 130 step and decomp-repair's `arm_offset_byte_array_member` (#5723: it now reads the subscript) the last one.

Failed experiments that would otherwise be repeated: written as `for (i = 0; i < len; i++) *dst++ = p[i];` the function
scores 940 under both flags; the stepped pointer has to be set inside the `if (n < len)` in front of a `do` loop. `-O1`, alone or
with `-freorder-blocks -fgcse -fschedule-insns2`, is 2395 or worse.

What is controlled evidence and what is one function: the four profiles are one source with only flags changed. That the
game was built with these flags is not shown: a sibling finding (gba-gcc-296-near-misses-are-gcc-30.md) reads
`-freorder-blocks` under 2.96 as GCC 3.0 at `-O2`, which the app has no toolchain for; this function was not tried there.
