---
title: KMC GCC list scan whose repeated constant switch is an inline selector
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-26
---

A 91-instruction N64 scan of a byte list. m2c gave up on the control flow (gotos only, 3050) and wrote the same
three-case `switch` that only picks a mask out twice. Two signs that it was an inline function: 8 bytes of frame that
nothing uses, and the tested byte copied to another register just before the second `switch`.

As `static inline s32 sel(void) { s32 mask; switch (G) { ... } return mask; }`, called twice, with the byte in one `u8`
local: 600 at the first compile. The last two rows were `beqz` against `beql` with the loop's step in its slot: the loop
is `for (p++;; p++)` (or a `goto` loop), not `while (1) { p++; ... }`, whose loop note at the skipped-to label changes the
branch prediction: 0.

decomp-repair, from m2c's draft: `m2c_goto_constant_switch_inline_selector` (3050 -> 500),
`second_masked_byte_through_first_unsigned_local` (205), then the older `constant_local_narrow` (0). One function, no
controlled test.
