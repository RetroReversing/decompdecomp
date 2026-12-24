---
title: hud screen dropped outputs and stepped row giv
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: observation
date: 2026-12-24
---

A 452-instruction N64 HUD screen (a 14-row player table, then three strings passed to another draw helper), compiled
with `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`. The saved best scored 546 with a frame 0xB0 too
large.

Three steps, judged by the app's judge (546 -> 0):

- A callee matched as `void f(void *)` forwards `$a1`-`$a3` to its own callee. m2c dropped the three stack addresses
  the target sets before the `jal`, so one of the locals was later read without ever being written. Passing them
  through (prototype left unspecified) and typing the third slot as a buffer the size of its sibling: alone 546 -> 187.
- An unused `u8 sp[256]` that an earlier search had put in a nested block to size the frame has to go with it
  (alone no change; with the first step 130).
- m2c's hand-stepped row value, its `<< 16` companion (read as `>> 0x10`) and a hoisted address local are one loop
  counter: `y = i * 9 + 0x4E` at the loop head, `(s16) y`, and `&symbol` written in the calls (alone 416; all three
  steps 0). Removing only the stepped values and keeping the hoisted address local was worse (130 -> 250).

decomp-repair rules `stack_outputs_passed_through_one_argument_callee` (546 -> 130) and
`stepped_row_and_halfword_giv_from_counter` (130 -> 0) reproduce it. The buffer size is taken from the sibling
buffer, a guess that the judge checks. One function: an observation, not a controlled result.
