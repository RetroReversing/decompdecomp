---
title: A GBA save chip size probe: rotated compare loops, a doubling loop and the fallback test after the body
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-25
---

A 235-instruction GBA function that finds a cartridge's save chip size: it reads three id bytes, tries a one-byte
write and read back, then compares two 16-byte buffers at doubling offsets. The game's project default is GCC 2.96
(`camelot-gcc`); this function and its copy elsewhere in the ROM are `old_agbcc -mthumb-interwork -O2`. The sign was
that no literal is loaded into `r3`: `r3` appears only as a scratch copy (`ldrb r3, [r6]`), and the code after the
literal pools is in source order.

The same C, measured with the judge:

- `agbcc`, globals as `*(s32 *)0x03......`: 3390. `old_agbcc`: 3250.
- `agbcc`, globals as `extern s32 D_03......;`: 485. `old_agbcc`: 0.

Written with literal addresses, the second global's address is computed from the first (`adds r1, #4`) and equal
stores at the ends of the arms are merged; written as symbols each address has its own pool word and the arms stay
apart. The 485 left under `agbcc` are byte loads through a second register (`ldrb r1, [r5]; mvns r0, r1`), which
only `old_agbcc` gives.

From m2c's draft, by rule (each step improves the score, no hand edit): `arm_frame_stack_object` 9806 -> 5790,
`goto_rotated_buffer_compare_for_break` 5770, `goto_doubling_probe_for_break` 4980,
`goto_guards_fallback_test_after_body` 3250, `thumb_constant_address_casts_as_externs` 0.
Without one of the middle three the last score is 2140, 1950 or 6775.

`prove_chain.py --families all` with the library before those rules went 9806 -> 5790 -> 5390 -> 5130 in 400 judged
variants, taking `join_tail_arm_split` and `goto_backward_loop` (the doubling loop as `for (;;)`), and was stopped
there by the cap; whether it would have gone further was not measured.
