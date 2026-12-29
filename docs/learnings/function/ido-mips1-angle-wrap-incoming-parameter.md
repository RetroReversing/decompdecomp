---
title: IDO MIPS I keeps the wrapped angle in its incoming floating register
kind: function
compiler: ido-7.1 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
evidence: verified
date: 2026-12-29
---

A 31-instruction N64 gameplay routine wraps an angle in degrees. It divides
by one revolution, converts the quotient to an integer with truncation,
and subtracts that many whole revolutions. A negative remainder gains one
revolution. The target keeps the angle in its incoming `$f12` through both
arithmetic updates and uses `mov.s` in the return delay slot to put it in
`$f0`.

The historical draft assigned the subtraction to a new local and scored
1450 under the project's MIPS II profile. Existing MIPS I diagnostics
scored that draft 590. Subtracting in place from the float parameter and
applying the negative correction to the same parameter scored 0 under
MIPS I. The linked judge and the app verified all 31 instructions, and
the app applied MIPS I to this function.

The comparable C change is the in-place parameter update in place of the
draft's separate result local. The [rounded-angle case](ido-mips1-rounded-angle-in-place.md)
uses the same source pattern for a different float operation.
