---
title: Two if arms that make the same store: one store under || gives the loop counter the first saved register
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

A 128-instruction function (Top Gear Rally 2 `func_8001B204`, a controller pak slot search; the look-alike in another game of
the same engine has the loops in another order) with four loops over a counter and a `result` local. The first loop, as the matched
look-alike writes it:

```c
if (result == 1) {
    slots[i].err = result;
} else if ((result == 0xA) & (retry != 0)) {
    slots[i].err = result;
} else {
    goto done;
}
```

This compiles to the target's instructions, only one `sw`, because jump optimisation merges the two arms. But 185 is left: the
counter and `result` have `$s0` and `$s1` swapped in 37 places. One store in the source is exact (app's judge, 185 to 0):

```c
if (result == 1 || ((result == 0xA) & (retry != 0))) {
    slots[i].err = result;
} else {
    goto done;
}
```

Likely why (not checked in a dump): the arms are merged after registers are given out, so while priorities are computed the
duplicate store still counts as an extra use of `result` inside the loop, which lifts it above the counter.

**Failed:** a separate counter per loop, in all 15 ways of sharing (best 85), with and without a separate status local in the first
loop (no change); early returns instead of `goto done` (185 and 1285); the inverted test with the `goto` first (800).

**Try it when** two saved registers are swapped, everything else is equal, and two arms of the source end in the same store or call
that the target has once.
