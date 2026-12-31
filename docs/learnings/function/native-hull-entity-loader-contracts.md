---
title: Native hull recursion and entity loading retain exact contracts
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
| `func_80048258` | 342 | 1 | `5346738c6efa908ae0e7f4ade2bdafb549153938b385ed56f7c9ffa568fe8110` |
| `func_80041F90` | 112 | 2 | `fb2f180bc1dc5151d3bc6bea70ddedb3d29b8a3311f3b3d135fc0c970b9c8d70` |

Profile 1 (IDO 5.3):

`-O2 -g0 -mips1 -32 -Wab,-r4300_mul -non_shared -G 0 -Xcpluscomm -fullwarn -nostdinc -woff 624,649,838,712,516,513,596,564,594,709,807,835 -D_LANGUAGE_C -D_FINALROM -DNDEBUG -DF3DEX_GBI`

Profile 2 (IDO 5.3):

`-O2 -g0 -mips1 -32 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Recursive hull checking retains precision and seven real arguments

`func_80048258` is `SV_RecursiveHullCheck` in `src/world.c`. Its genuine signature
has seven arguments: hull, node, two fractional distances, two points and trace,
with signed-word return. Recursive calls use that same contract; actual point-
contents consumes hull, node and point. Complete 40-byte hull, eight-byte
clipnode, 20-byte plane and 52-byte trace records retain consumed fields and
actual alignment. Entity is only an opaque pointer here; no actor schema is
needed. All native locals are consumed.

Leaf flags, axial/dot-product plane distance, same-side recursion, near/far
crossing, fraction clamp, midpoint loop, trace orientation and solid backoff
retain exact native order. Unsuffixed double epsilon 0.03125 and backoff 0.1
retain their float/double conversions; both referenced 0.1 pools were
independently checked in the owned ROM. No instruction listing or pool bytes
are published here. The first full native cohort matched all 342 rows; an
older hand reconstruction is a different source/context.

This relies on valid hull node/plane indices, vectors and negative contents
codes. No invented epsilon helper, malformed-input guard or extra argument was
added to obtain equality; the native domain does not imply arbitrary recursion
or malformed-geometry safety.

## Entity loading uses the true spawn callback record

`func_80041F90` is `ED_LoadFromFile` in `src/pr_edict.c`. Actual model/game/server
context, full globals, 720-byte entities, spawn flags and the eight-byte spawn
record retain complete control/data order. That record has a name pointer and
a void, no-argument callback. Its signature is supported by the actual source
field declaration and native no-argument/no-meaningful-return dispatch, not
record width alone. The actual function-pointer local, entity pointer, time/
self publication and callback order remain unchanged. The spawn table remains
externally declared, with no new data or classname cache.

Parse, indexed-entity lookup, allocation, entity parse and free contracts follow
real consumed arguments/returns. Actual server base is separately established
by multiple world-model/count/pool member accesses rather than an address-
literal alias. String-heap cursor/remaining length, three difficulty filters
and rollback after freed entities preserve native state behavior.

Earlier complete-schema and callback controls reached 370 on other sources;
the first actual-native cohort matched 112 rows. This does not isolate one
callback load, ownership declaration, local group or compiler profile as the
cause, and gives no general signature proof for unrelated entity callbacks.

## Saved verification

| Function | Applied exact trial |
| --- | --- |
| `func_80048258` | `1f3bd1abbd24c8629b5f` |
| `func_80041F90` | `814f4bfa10b2d01f1fac` |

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
