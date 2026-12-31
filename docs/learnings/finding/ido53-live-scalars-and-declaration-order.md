---
title: IDO 5.3: compose used scalar staging with declaration order
kind: finding
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-31
---

A native Quake brush-model renderer reached a byte-identical 224-instruction match after staging real
consumed scalar values and then reordering the same outer declarations. The final isolated change
was declaration order: **14 → 0**, with the target frame already `0xb8` before that change. Inner
vector declarations, their block, all values and all executable statements stayed unchanged.

Exact profile: `IDO 5.3 -O2 -mips1 -G0 -non_shared -Xcpluscomm -Wab,-r4300_mul`.
The app verified exact trial `1f0d3676978a918a596c`, saved its source/header/profile together, and the
saved diff reported matched score 0. Full game-derived sources and the control matrix remain private
in repair request `1798686096-0570`; no game C or ROM bytes are reproduced here.

The renderer corresponds to the published `R_DrawBrushModel` structure, adapted to its native N64
interfaces and draw commands. Correct pointer strides, actual three-float buffers and callee interfaces
were prerequisites. Copying desktop graphics operations absent from the target was not part of the match.

### Measured controls

| Source/control under IDO 5.3 O2 MIPS I | Score | Observation |
| --- | ---: | --- |
| Typed native form with literal backface thresholds | 34 | All opcodes/registers/order agree; frame `0xa8` |
| Two vector-declaration scope lifts from that form | 34 each | Did not solve layout |
| Used function-scope double threshold locals instead | 32 | Frame `0xb8`, but object offsets still wrong |
| From literal 34: named consumed culling result **and** refreshed surface count | 22 | Bounds offsets agree; frame `0xb0` |
| From 22: named raw masked plane-back flag | 14 | Frame `0xb8`; inner vector offsets agree |
| From 14: reorder existing outer declarations only | **0** | Bounds and rotated-state home differences close |

The 32 form was an alternative branch, not a prerequisite for 22 or 14. The final source used literal
thresholds. Saved floating-point registers do not prove that the original source named threshold locals.
The culling-result and surface-count changes were tested together; their individual effects were not isolated.
The count remained refreshed after possible drawing calls, preserving callback-sensitive reload behavior.
The flag retained its raw masked value rather than becoming a normalized boolean.

The following **generic, uncompiled illustrative declarations** show the final order change. `Mesh`,
`Face` and `Plane` are placeholder types; this is not a standalone program or a tested synthetic regression.

```c
/* Before: every scalar and vector is actually used. */
float lower[3], upper[3];
int rotated, culled, count;
Mesh *mesh;
int index;
Face *face;
float distance;
Plane *plane;
int back;

/* After: same objects, widths, uses and inner block. */
int culled, count;
float lower[3], upper[3];
Mesh *mesh;
int index;
Face *face;
float distance;
Plane *plane;
int back;
int rotated;
```

At score 14, the frame and inner vector offsets matched, but both bounds vectors were eight bytes above
the target and the rotated-state spill was 32 bytes above it. The declaration-only control corrected those
remaining offsets. It added no objects, unused published declarations, padding, volatility or assembly.

The same earlier literal source scored 164 under IDO 7.1 with
`-O2 -mips1 -G0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`, versus 34 under 5.3.
**The final ordered source was not measured under 7.1.** The intermediate profile comparison does not
establish that the final source requires 5.3.

This is one verified endpoint and an isolated declaration-order control, not proof of original N64 variable
names, a universal stack-placement rule, or a particular compiler pass. Once real ABI and value-flow
errors are corrected, inventory consumed results and preserve their lifetimes before considering a bounded,
evidence-backed order change. Related evidence: [paired used call results](ido53-paired-call-result-guards.md),
[earlier declaration-order observations](ido-sp-declaration-order.md), and
[retesting canonical source after a profile change](ido-retest-canonical-source-after-profile-change.md).
