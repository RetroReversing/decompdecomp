---
title: ARM-mode GBA functions of a GCC 3.0 game are camelot-gcc without -mthumb, not agbcc_arm; a call's byte argument needs a volatile read
kind: finding
compiler: camelot-gcc (GCC 2.96) -O2 -mthumb-interwork -mcpu=arm7tdmi -freorder-blocks
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a run of ARM functions (`mov ip, sp; push {r4, ..., fp,
ip, lr, pc}; sub fp, ip, #4`) in the game of gba-gcc-296-near-misses-are-gcc-30.md, set to `agbcc_arm -mthumb-interwork -O2`. Notes on
them said the flags made no difference, because only agbcc_arm's had been tried. The run is built like the Thumb code: GCC 2.96 makes
ARM code when `-mthumb` is left out.

The source change, and the measured result before and after (the isolated judge; the app recorded 0 for the first two functions and
for their copies elsewhere in the ROM):

| function | under agbcc_arm | the change | under GCC 2.96, ARM |
| --- | --- | --- | --- |
| text loop, 22 instructions | 1145 | none | 80 |
| the same | | `x = arg0` dropped, the parameter stepped | 60 |
| the same | | and `f(x, y, c, *(volatile u8 *) p)` | 0 |
| text loop with an escape character, 36 | 1545 | a plain `while` with one `u8 ch` | 0 |

The byte argument: the target has `ldrb r3, [r4]; mov r0, r5; mov r1, r8; mov r2, r6; bl`, ours `mov r0` first. In the `-da` dumps GCC 3.0
keeps the byte in a register of its own until after combine, so the load has the highest priority in the first scheduler. In 2.96 combine
folds it into the argument's set, whose priority ties with the moves. combine leaves a volatile load alone. It is a lever for 2.96, not
evidence that the game's pointer was volatile. decomp-repair #5733 has both edits as rules (`arm_call_byte_argument_volatile_read`,
`arm_integer_parameter_copy_stepped_in_place`).

Three more functions of the run are exact from plain typed C under a scratch GCC 3.0 `-O2 -mthumb-interwork -mcpu=arm7tdmi`, and not under
2.96, with `-freorder-blocks` and without it: a run-length decoder (1220 and 910), a run-length size counter (2265 and 2070) and a byte
histogram's least used value (960 and 960). They were matched later: gcc296-arm-mode-arms-kept-conditional.md.

Failed experiments that would otherwise be repeated:

- For the byte argument: a `static inline` wrapper, a `u8` local set just before the call, an `s32` parameter in the callee's prototype and
  21 single optimizer flags all stay at 60 or are worse. A local shared with the loop's test is 235.
- The volatile read in the function with the escape character, where the byte is compared first: 240 (an extra `and`).
- For the decoder: without `-freorder-blocks` only its two arms `*dst++ = b; size++;` differ. 2.96 merges them (jump.c's cross-jumping,
  which no flag turns off) and 3.0 does not.

What is controlled evidence and what is one function: the volatile read is one function and its copy; the compiler is five functions.
The GBA profile probe (`consoles/gba/profile_probes.py`) now judges an agbcc_arm function this way in a game that uses GCC 2.96.
