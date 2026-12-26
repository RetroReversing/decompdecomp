---
title: A wrapped-text drawer steps its offset and length in place, and a searched best can be a wrong program
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 180-instruction N64 function: a scissor packet, a loop that wraps, aligns and draws one line a pass, and a second
packet. The saved best stood at 1126 and was wrong: it passed the font first to a callee that takes the text, and added
each line's alignment to the x parameter, so x moved from line to line. Mending it one step at a time scored worse every
time (1181 to 5446). Written once from the target it was 0 at the first compile (the app's judge):
the SDK's scissor macro, records for the font and the clip rectangle, `switch` on a `u32` alignment, the line's x in its own local
set in every case, and the length parameter itself counted down.

One change at a time from the exact source: the command byte last in the packet's first word 260; m2c's temporaries for
the offset and the length between their two steps in a pass 140; `do`/`while` behind an `if`, `s32` prototypes and
locals set after the packet 0, so those do not matter.

With everything right but a local copy of the length parameter: 4169, one copy.

Controlled: decomp-repair `loop_value_stepped_twice_in_place` (#6491) makes 140 -> 0 and `parameter_copy_drop` 4169 -> 0.
From m2c's draft (10987) the library reaches 5897.
