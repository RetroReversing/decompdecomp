---
title: IDO ROM offset typing and MIPS I store scheduling
kind: function
compiler: IDO 7.1 -O2 -mips1
evidence: verified
date: 2026-12-26
---

A short state initializer called a ROM transfer wrapper before clearing two
globals and setting its next callback. The wrapper's matched signature took
a signed integer ROM offset. The saved caller passed the linker symbol as a
pointer. IDO used the argument register for both halves of that address while
the target loaded the high half into a separate register.

The existing `ido_integer_rom_start_argument` repair supplied the signed cast,
with the length still expressed as the difference of the end and start
symbols. The configured profile was IDO 7.1
`-O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`.
That change improved the app's score from 70 to 60. The remaining difference
was a byte store scheduled on the other side of the global pointer load.

The app's earlier profile probe had recorded a score of 10 on the unedited
source with `-mips1`. With the cast and that profile, the isolated judge
returned 0 both with the existing declaration and with the callee's matched
prototype. The app reverified and saved the latter source with the MIPS I
profile, changing only the ISA level among the flags. This case extends the
[integer ROM start observation](../finding/ido-rom-start-integer-argument.md)
with a second, independently measured scheduling effect.
