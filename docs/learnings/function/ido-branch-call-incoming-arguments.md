---
title: Incoming MIPS argument registers on mutually exclusive call paths
kind: function
compiler: ido-7.1
evidence: verified
date: 2026-12-26
---

One 15-instruction N64 wrapper was built with IDO 7.1 and
`-O2 -mips2 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`.

A conditional branch jumped over one call to reach a second call to the same callee.
Both paths loaded a different string address into `$a2`. Each path reached its call
with `$a0` and `$a1` still holding the caller's first two parameters. The draft
included the parameters only in the first call. In the alternate arm, it emitted
the label as the sole argument. In schematic C, the repair was
`draw(label)` → `draw(x, y, label)`.

The isolated judge reproduced the starting score of 10. The all-family search
scored 25 children without improving that score. Adding `-mfp64` to the profile
failed to compile the starting source. Forwarding both parameters under the
original profile produced linked byte equality and a live score of 0.

This is one verified match. A repair can use the sibling call to establish argument
positions, then trace the branch and its delay slot to establish incoming register
liveness. The `jal` in the sibling arm appears earlier in the listing but is
unreachable on the alternate path.
