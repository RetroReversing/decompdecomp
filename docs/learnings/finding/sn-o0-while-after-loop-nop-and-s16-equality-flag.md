---
title: SN GCC 2.8.1, an -O0 loop after a loop, an s16 equality flag and a kept 24-bit mask
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O0/-O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:
Three N64 functions, all on SN GCC 2.8.1. A 202-instruction loader that copies `$sp` into `$fp` (-O0), a
267-instruction event switch (-O2) and a 312-instruction gbi texture load (-O2).

The source change, and the measured result before and after (scores, the judge used):
The app's judge.
- At -O0, a `while` written straight after another loop's closing brace left an extra `nop` between the first loop's
  back jump and the second loop's condition. The second loop in a block of its own: 100 -> 0. Rule
  `unoptimized_loop_after_loop_braced`.
- At -O2, `on = obj->kind == 1;` with `s32 on` kept one register and tested it directly. With `s16 on` the target's
  `move $v0,$s4; beqz $v0` copies appeared (2185 -> 125); the flag helpers inside then needed
  `static_helper_opened` or an `s16` value parameter (-> 0). Rule `equality_flag_local_s16`.
- `((c & 0xFFFFFF) << 8) | (c >> 24)` in a display-list word loses its `and`. The three byte lanes written out
  (`((c & 0xFF0000) << 8) | ((c & 0xFF00) << 8) | ((c & 0xFF) << 8)`) keep it, with the mask's `ori` once per use:
  210 -> 0 by the library family `low_rgb_mask_shift_byte_lanes`.

Failed experiments that would otherwise be repeated:
For the mask: bit-field colour records, masks in locals or inline helpers and `do {} while (0)` between the two
words folded the `and` away or built one shared constant.

What is controlled evidence and what is one function:
One function for each point.
