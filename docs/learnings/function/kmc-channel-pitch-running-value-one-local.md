---
title: A pitch value read, scaled and offset in place is one float local (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

A 69-instruction N64 channel pitch setter of an audio player, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`, stuck at 25 after
33 attempts with five float register rows and every instruction right: the target adds the parameter and a member into
a scratch register and that into the running value (`add.s $f0, $f8, $f0; add.s $f6, $f6, $f0`), ours the other way round
(`add.s $f4, $f8, $f0; add.s $f4, $f4, $f6`).

The source has one local for the whole pitch: read, optionally interpolated, offset, compared, and later set to the
ratio. m2c's draft gave the offset sum a local of its own:

```c
t = arg2 + p->base;          /* 25 */
t += v;
if (t != p->last) { p->last = t; v = f(t * K); ... }

v += arg2 + p->base;         /* 0 */
if (v != p->last) { p->last = v; v = f(v * K); ... }
```

`fast_judge.py` 25 -> 0, then `compile_and_diff` in the app: byte-identical. `v = (arg2 + p->base) + v;` is 0 too.

decomp-repair #6376 adds the shape to `float_first_set_reads_dying_local_in_place` (its first site needed one statement
and a sum local never used before). Run on the 25 source, the rule's one child is the match.

Failed experiments: the sum held in the other local first (`t = arg2 + p->base; v += t;`) 75, since `t` is also the
interpolation's base and both then share a pseudo. Earlier attempts: `t = v + (arg2 + p->base);` 55, a separate local in
the second branch 75.

One function; the compiler's reason (one pseudo for the running value, a block-local scratch for the sum) is read from the
registers, not from a dump.
