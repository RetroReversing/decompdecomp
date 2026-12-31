---
title: Native BSP face conversion retains record and allocation domains
kind: function
compiler: IDO 5.3 -O2 -mips1 (complete per-function profiles below)
evidence: verified
date: 2026-12-31
---

The complete community native-reference cohorts use [jnmartin84/quake-64 commit
6951f2455d0c70eb6bb5527851bfb13ebafe952a](https://github.com/jnmartin84/quake-64/tree/6951f2455d0c70eb6bb5527851bfb13ebafe952a).
The owned-target correspondence and ordinary local byte-exact results were
independently verified. Community source is not proof of the original author's
C. These are complete body/declaration/macro/API/profile cohorts; a successful
cohort does not isolate one edit or compiler mechanism. No game C, instruction
listing, ROM bytes or audio content is included here.

## Frozen exact cohorts

| Function | Equal instruction rows | Profile | Final source SHA-256 |
| --- | --- | --- | --- |
| `func_8002B218` | 201 | 1 | `4312d63e472f32beb967e2d2396b032812ee56cbd24594eb6b959d992dc94a57` |

Profile 1 (IDO 5.3):

`-O2 -g0 -mips1 -32 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Full disk/runtime records and helper consumption

`func_8002B218` is `Mod_LoadFaces` in `src/model.c`. The actual complete model
context and 20-byte disk-face record distinguish signed halfword plane, side,
edge-count and texture indices from word edge offsets and light offsets.
Runtime planes, surfaces, texture info and model fields keep their genuine
consumed roles. Real conversion-loop, plane, dimensions, sample and lightmap
locals replace fragmented guesses; there is no fabricated prefix extent or
new object. Actual sky/water flags and the two lightmap passes are preserved.

Direct helper declarations were checked against native consumption: the temporary
allocator returns a pointer despite a stale integer annotation in the donor
header, the reader takes three arguments, the extent helper is void with one
argument, and the native comparison and copy helpers retain their actual
three-argument contracts. A familiar helper name alone does not establish a
standard-library signature.

## Allocation dominance has a valid-map precondition

The first pass computes aggregate lightmap length and allocates a buffer when
that length is nonzero; the second pass repacks eligible samples. For valid
maps, sampled non-sky/water surfaces have positive computed dimensions, so a
second-pass buffer consumer follows a nonzero-length allocation. Missing samples
use the native blank-lightmap behavior, and sky/water surfaces remain excluded.
This evidence does not make malformed map counts, dimensions, allocation sizes
or arbitrary sample pointers safe. No artificial initialization was introduced
to force a lifetime or hide that input-domain requirement.

The earlier open score was 8799 and a historical profile trial scored 3953 on
a different source. The first full native body/context/profile cohort matched
all 201 rows. The result does not isolate a field declaration, allocator type,
local group, constant or compiler flag as a sufficient repair.

## Saved verification

| Function | Applied exact trial |
| --- | --- |
| `func_8002B218` | `d1fcbcf4aa40e129d8b6` |

Each compiler_experiments trial was applied by trial ID and the ordinary save
recompiled the candidate. Read-only checks verified both best and matched source
SHA-256 values, shared header
`0b6af21b846a713f276f53a802682475e3e3c119fafce9f29b6ce40901224b43`
and the actual saved function compiler/complete flag override against the exact
profiles above. Independent saved-diff rereads confirmed every instruction row
equal at score 0 for every listed function. The owned claims and batch holder
were released and removed after the terminal saves.

## Repair applicability and limits

Existing type, macro, callee-contract, live-role and source-order families may
cover individual edits. No generated repair child or controlled regression is
claimed here. The remaining gap is authenticating the counterpart and its full
consumed context before proposing a rewrite. Pointer width alone cannot prove
function arity, a matching extent cannot establish ownership, and exact bytes
cannot establish a portable C contract beyond the native input domain. No new
storage, unused role, artificial padding or fake argument was introduced.
