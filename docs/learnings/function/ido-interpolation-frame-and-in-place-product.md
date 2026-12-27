---
title: IDO endpoint declaration order and compound multiplication match an interpolation return
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-27
---

An interpolation helper converts a scaled double to an integer sample index,
selects two consecutive float endpoints, and calls a four-double interpolation
routine. It uses a float fallback outside the table range and multiplies the
result by the sign of the original sample. The saved source scored 505 under
IDO 5.3 `-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.

A typed float table, double parameter view, explicit positive/negative sign,
and two named widened endpoints preserved the target operation widths and
order. Assigning the sign product back to the interpolation result gave a
13-point candidate. It had the full 61 instructions, but a 0x38 frame and a
multiply with the source registers exchanged.

Moving the two actual double endpoints above the parameter view and other
locals restored the 0x48 frame and the argument home at frame offset 0x48,
reducing the score to 5. From the 13-point candidate, changing the final
assignment to `value *= (f64)sign;` independently corrected the multiply
operand order and scored 8. Applying both changes scored 0, which the app
recorded as byte-identical. A two-element double array for the endpoints
scored 595. A two-member record scored 13.

The JSON repair `double_compound_product_before_return` covers the last
step from the 5-point typed checkpoint, using the integer conversion, in-place
multiply, and return-slot move as its assembly evidence. Endpoint declaration
order was verified separately as a manual change to the same function.
