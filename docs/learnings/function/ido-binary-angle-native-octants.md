---
title: Binary angles: native double coordinates and a public octant algorithm
kind: function
compiler: ido-7.1 -O2 -mips1
evidence: verified
date: 2026-12-31
---

The target selects one of eight octants with double comparisons, negates negative
coordinates, calls a ratio-index helper and loads a word from an angle table.
Its native contract is two double coordinates, in `(x, y)` order, returning a
`u32` binary angle. A full turn wraps modulo 2^32. This is not the desktop
`atan2(y, x)` contract returning radians.

The public counterpart is id Software's
[Doom `R_PointToAngle`](https://github.com/id-Software/DOOM/blob/master/linuxdoom-1.10/r_main.c#L271-L352).
Its octant decisions and quarter-turn corrections explain the target's branch
tree. The reconstruction retains the native adaptations: direct double
coordinates without a view-origin subtraction, the game's double-ratio helper
instead of fixed-point `SlopeDiv`, and the existing word table. Coordinates
are negated in their own parameters when their octants require it; unsigned
angle arithmetic preserves wraparound and the observed one-unit boundary
corrections. No new table data, wrapper, padding or arguments were introduced.

Two native callers establish the ABI independently of the draft. The radians
wrapper exchanges its own `(y, x)` double arguments before calling, compares
the returned word with an unsigned half-turn threshold, then performs unsigned
word-to-double conversion. The one-argument arctangent wrapper passes the
double pair `(1.0, value)` and uses the same conversion. The index helper
divides two doubles, scales by 2048, converts to an integer and clamps values
above 2048; it is not an integer fixed-point helper.

The catalog boundary spans 8208 bytes. Reading it in place established that the
first 2049 logically indexed words are nondecreasing, from zero through the
binary angle for 45 degrees. The next 12 bytes are zero, consistent with
alignment; no additional used indices were established. The original C
object's extent and ownership of those trailing bytes remain unproven.
For finite coordinates, the octant branches feed the helper
nonnegative magnitudes with numerator no greater than denominator and a
nonzero denominator. Its indices therefore lie in 0..2048. The native
both-zero case returns zero before dividing, and its sign comparisons and
axis cases are preserved. This domain argument does not establish behavior
for NaNs or infinities; no additional handling was invented for them.

The previous saved source scored 5617 under its recorded MIPS2 profile; an
earlier note recorded 1534 for that source under IDO 7.1 MIPS1. The complete
native-adapted reconstruction scored **0 on its first compile**, with all 135
instructions byte-identical, using `ido-7.1` and the complete flags:

```text
-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712
```

An independent normal judge and the app's ordinary trial/save path confirmed
the exact source, header and function-specific profile. No extra compiler
experiments were run after the first exact result.

This is one verified reconstruction, not an isolated causal experiment. The
changes combine the public octant structure, native parameter updates, typed
array access and caller-supported unsigned semantics. Their individual score
effects were not measured. Start with donor/source identification and native
ABI checks before tuning the draft's temporary registers; this evidence
does not establish a new generic repair rule. Private source, addresses and
game bytes are omitted.
