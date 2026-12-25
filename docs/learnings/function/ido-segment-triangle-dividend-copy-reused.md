---
title: a quotient stays a local when its dividend's copy is reused (segment against triangle)
kind: function
compiler: IDO 7.1 and 5.3 -O2 -mips2 -G 0 -non_shared
evidence: verified
date: 2026-12-25
---

A 401-instruction N64 test of a segment against a triangle whose vertices are `s16` rows of a table: optional scaling
by `1.0f / scale`, a bounding-box rejection, a normal by cross product, then `t = n / d` tested against 0 and 1 and
one of three inside tests, each storing `n / d` again through an out pointer. Exact (0 with the app's judge) under
ido-7.1 and ido-5.3, `-O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.

What the target showed: the `div.s` result is moved to a register of its own (`mov.s`), and the later stores load both
homes from the frame and divide again. Written plainly (`t = numer / denom; .. *out = numer / denom;`) uopt carries the
expression to every use, joins the divisions and spills the result: 6348. What works is a scratch float that the code
sets again later:

    u = numer;
    denom = ..;
    if (denom != 0.0f) { t = u / denom; } else { return 0; }
    ..
    u = normal.z;
    if (u == 0.0f) { .. *out = numer / denom; .. }
    if (u > 0.0f) { .. }

The second assignment kills the expression `u / denom`, so `t` stays a local and `numer / denom` is a new expression.
`t = u / denom` with no later assignment to `u`: 5649. `t = numer; .. t /= denom;`: 610.

The other steps, on typed C:

- The two edge vectors stored member by member in turn (`e1[0]; e2[0]; e1[1]; e2[1]; ..`), as the target stores them:
  4156 -> 2138. It also fixed the rotation of the float temporaries.
- The normal as a record with named members and not `f32[3]`: the operand order of `(az - z0) * n.z`. The edges give the
  same bytes either way.
- `lo = hi = first;` for the box's two ends. Two statements a pair load them into each other's registers.
- One local for the reciprocal and the quotient, and `z1 - z0` written out at both uses, for the frame.

From m2c's untouched draft (19062) decomp-repair's rules reach 0 in 18 steps. The largest are
`m2c_halfword_rows_read_by_subscript` (18591 -> 11363), `m2c_tested_quotient_else_return` (5168 -> 166) and
`ido_tested_quotient_dividend_scratch_copy` (8503 -> 5168).
