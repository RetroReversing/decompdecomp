---
title: IDO retains single-precision division by integer eight
kind: function
compiler: IDO 5.3 -O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul
evidence: verified
date: 2026-12-27
---

An 89-instruction N64 movement routine divides a single-precision
field by eight before clamping and storing it. The target loads the
single-precision value 8.0 into a register and uses `div.s` with that
register as its divisor.

Changing `x / 8.0f` to `x / 8` took the saved candidate from 990 to 0
by itself. The first operand has type `f32`, so the integer operand is
converted to the same single-precision value. IDO lowered the
float-literal version to multiplication by 0.125 and retained division
for the integer token. The app verified the linked bytes.

Putting 8 in an integer local before dividing still scored 990. A fully
typed record view improved from 2000 to 920 with the integer token,
providing an independent source control for the opcode change. The
exact match used the existing field expression and preserved the
verified double constant in a later calculation.
