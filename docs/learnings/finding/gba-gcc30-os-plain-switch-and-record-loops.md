---
title: gba gcc30 -Os record loops and a switch value left in r1
kind: finding
compiler: GCC 3.0 (gcc-3.0-gba) -Os -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

Three functions of a GBA cheat device (116 to 138 instructions, Thumb): a list rebuild, a builder of a record list in
nested loops, and a printer with a jump-table `switch`.

The source change, and the measured result before and after (scores, the judge used):

- Record loops: plain `for (;;)` and `while (n--)` over a record pointer (`out->type = 2; out->value = (u32)p; out++;`)
  was 675 at `-O2` (the constant 2 and the loop's -1 in other registers) and 0 at `-Os` with no change to the C.
- Printer: plain `switch` 5755 at `-O2`, 2780 at `-Os`. Writing `(s32) value < 0` as `value & 0x80000000` gave 15
  (the sign test moved its arm out of line). The last 15 were `ldr r3; cmp r3` against the target's `r1`: the
  `default` arm's call also takes the switched value (decomp-repair `arm_switch_value_passed_to_default_call`), 0.
- List rebuild: `switch` with a returning `default`, 1570 at `-O2`, 80 at `-Os`, 0 at `-O2 -fno-gcse` (applied before
  `-Os` was suspected); with global CSE the second copy's destination and the returned pointer shared a register.

Failed experiments that would otherwise be repeated:

Twelve spellings of the counted inner loop (`for`, `while (--m != -1)`, `do {} while (0)` fences, `u32` or `u8 *`
fields) all compiled to the same 675 at `-O2`: change the profile, not the loop.

What is controlled evidence and what is one function:

Exact bytes for all three. The `-Os` result covers two of them; the `-fno-gcse` one was not re-fitted at `-Os`.
