---
title: A proximity loop: squared differences written out in the sum, neighbouring globals as one record (KMC GCC 2.7.2)
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What it looked like: a 149-instruction loop over an object list that compares squared 2D distances (`mul.s`, `trunc.w.s`)
with a limit scaled by 1.2f, tests a height difference against 200.0f and calls one of two setters. Saved best 1185, with
`dx`/`dy` locals, a byte cursor over the globals (`q = (u8 *)&D; q2 = q + 0xC0;`) and gotos.

The signs and what they were:

- the second difference's operands loaded subtrahend first (`lwc1 $ft0, z(b); lwc1 $fv0, z(a)`): no locals, the distance
  macro written out, `(a.x - b.x) * (a.x - b.x) + (a.z - b.z) * (a.z - b.z)`;
- two saved registers exchanged, `mfc1 $s2; mtc1 $s2` in the limit: `lim = E; lim = lim * 1.2f;`, not one expression;
- `c.lt.s` against 200.0f twice, the negative arm after a `neg.s`: `((v < 0.0f) ? -v : v) < 200.0f`;
- one register holding a global's address with others reached at `-0x24`, `0x8` and `0xC0` from it: members of one record.

A typed rewrite with these globals as one record was 125 at the first compile (separate externs 925) and 0 once the
differences were written out. From the saved best, all four are needed: without one of them 125 (squares), 40 (limit),
660 (height test) or 345 (record). decomp-repair #6583 has rules for the first three (1185 -> 345); the record is on the
repair list.

Failed experiments: `static inline` distance helpers, by pointer or by value (2175); `dx = a; dx -= b;` (140); squaring in
place (465); a `for` header in place of the `while` with its steps last (895).

One function's match, accepted by the app's judge.
