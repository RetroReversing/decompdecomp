---
title: Sine and cosine of one angle: the angle in a local set before each call, scaled in place
kind: function
compiler: SN64 GCC 2.8.1 -G0 -mips3 -O2 -mfp64
evidence: verified
date: 2026-12-26
---

What the function looked like and the exact compiler and flags:
A 201-instruction N64 routine that draws one overlay twice, offset by the cosine and sine of a frame counter
(`sn-n64-281`, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`). Saved best 2475 from a machine draft.

The source change, and the measured result (isolated byte judge, then the app's match):
- plain typed rewrite with `x = o->x - cosf(ANGLE) * radius; y = o->y + sin(ANGLE) * radius;`: 4972; `o->y` is read after the second
  call, where the target holds it as a double across the call.
- `x` as a block local and `f64 y2 = o->y; y2 = y2 + sin(ANGLE) * radius;`: 755.
- `a = ANGLE;` set before each of the two calls, one local for all four: 190 to 200.
- the same as two statements, `a = counter * 4; a *= 0.017453294f;`: 0 (`mtc1`, `cvt.s.w` and `mul.s` all in `$f12`).

Why the third step moves code that has nothing to do with the angle (`-dS` dumps of both): at 755 the angle's chain is launched by
sched1 as a run of one-set pseudos and lands above the loads for `radius`, and above the address of the array stored before it. A local with
several sets is not launched, so the loads keep their place. Making the *other* loads two-set locals instead (240 to 180) moves
the same rows and stalls: when a group of loads is on the wrong side of a chain, look at which side should have the reused local.
The rule itself is in `compound-update-add-is-launched-by-sched1.md`.

Library: found by the existing families, `self_update_local_split` 755 -> 0, so a draft with the typed records is what was missing.

Failed experiments: the literal, the counter or the angle in a local for the cosine only (755), the order of the statements around it (755), the
array through a pointer local (755 to 5900).
