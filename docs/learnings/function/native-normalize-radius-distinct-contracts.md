---
title: Native normalization and radius retain distinct contracts
kind: function
compiler: IDO 5.3 -O2 -mips1 (complete per-function profiles below)
evidence: verified
date: 2026-12-31
---

Complete community native-reference cohorts use [jnmartin84/quake-64 commit
6951f2455d0c70eb6bb5527851bfb13ebafe952a](https://github.com/jnmartin84/quake-64/tree/6951f2455d0c70eb6bb5527851bfb13ebafe952a).
The owned-target correspondence and ordinary local zero results were independently
verified. Community source is not proof of the original author's C. These are
complete body/declaration/macro/API/profile cohorts, not isolated compiler causes.
No game C, instruction listing, ROM bytes or audio content is included. No extra
storage, unused role, volatile fence or fake argument was introduced.

## Exact profiles

Both use IDO 5.3. `vectorNormalize`:

`-O2 -g0 -mips1 -32 -Wab,-r4300_mul -non_shared -G 0 -Xcpluscomm -fullwarn -nostdinc -woff 624,649,838,712,516,513,596,564,594,709,807,835 -D_LANGUAGE_C -D_FINALROM -DNDEBUG -DF3DEX_GBI`

`func_8002C0AC`:

`-O2 -g0 -mips1 -32 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Distinct normalization APIs

The 41-instruction target is two-pointer, void-returning `normalize` in
`src/pr_cmds.c`. The one-pointer, in-place, float-returning `VectorNormalize`
in `src/mathlib.c` is a different already-matched function. The actual body
retains one used float, exact VEC3_DOT grouping, float square-root contract,
zero stores/early return, and reuse of that same local for the reciprocal and
three products. Its first complete native-reference control matched all rows.
No entity schema or artificial temporary is needed; local reuse alone was not
isolated as the cause.

## Radius precision and repeated predicates

The 61-instruction `func_8002C0AC` is `RadiusFromBounds` in `src/model.c`, with
the actual FABS macro, genuine three-float corner, integer loop and float-vector
Length contract. Absolute-value predicates compare against double zero, while
selected magnitudes and min/max magnitude comparisons remain float. Repeated
conditional expressions are not replaced with an assumed equivalent intrinsic.
The first native-reference control matched all rows. A different normalization
API, arbitrary NaN rewrite or wider intermediate is outside this evidence.

## Saved verification

| Function | Exact trial |
| --- | --- |
| `vectorNormalize` | `048f5e3a949e246a03d1` |
| `func_8002C0AC` | `383edadc75394d51b929` |

Each exact trial was applied by trial ID and recompiled by the ordinary save.
Read-only checks verified both saved source digests, the expected shared header
and each full compiler snapshot. An independent saved-diff reread confirmed
every row equal for each function above. Claims and the owned batch holder were
released and removed.

Existing type, macro, role-reuse and source-order families may cover individual
steps; no generated-child success is claimed for these complete cohorts. The
gap is authenticating the actual counterpart, declarations, contracts and bounds
before judging, rather than guessing them from names, addresses or pointer width.
