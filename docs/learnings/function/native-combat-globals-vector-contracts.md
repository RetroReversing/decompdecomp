---
title: Native combat retains complete globals and vector contracts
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
| `func_800021F0` | 186 | 1 | `e571610b0925c51ff207042786768218180344b4078dd3c9dba1ebc14fe8e6ea` |
| `func_800204AC` | 129 | 1 | `724c7b3ee4b524af6e93eb923cdadaa72804d5b9e608f5c27aad306878572c11` |

Profile 1 (IDO 5.3):

`-O2 -g0 -mips1 -32 -Wab,-r4300_mul -non_shared -G 0 -Xcpluscomm -fullwarn -nostdinc -woff 624,649,838,712,516,513,596,564,594,709,807,835 -D_LANGUAGE_C -D_FINALROM -DNDEBUG -DF3DEX_GBI`

## Boss missile vectors and globals

`func_800021F0` is `boss_missile` in `src/qc/boss.c`. The complete body retains
four genuinely consumed vectors and one float, actual vector macro grouping
and coordinate order, the full native globals record, and the proven
720-byte entity with its 660-byte variable region. Global axes are record
members rather than separate speculative externs. The two-pointer void
normalizer differs from the one-pointer length-returning API elsewhere.
Vector-angle, scale, multiply-add, length, launch, model/size and positional
sound contracts follow native consumed arguments. The model, flags, callbacks
and global reload order remain the donor cohort's order.

An older 46-score source used a partial globals context, separate axis externs
and manually reordered expressions under a different profile. Earlier 60 and
710 controls are not the exact donor source. The first complete native cohort
matched all 186 rows. This does not isolate macro line grouping, coordinate
order, globals aliasing or compiler version as the cause.

## Lightning keeps real widths and mixed precision

`func_800204AC` is `W_FireLightning` in `src/qc/weapons.c`. Its complete native
body uses two real vectors, a float cell count and a signed-halfword count,
with the full entity and globals declarations. No-ammo selection, underwater
radius damage, sound timer, recoil, ammo update, trace, beam message, final
damage and per-client rumble scheduling retain their order and real arguments.
The timer promotes float time to double for the actual 0.6 literal before
narrowing; beam data and the fourth floating damage argument follow the native
call setup rather than stale register guesses.

An earlier partial-schema source reached 50; changing only the signed-halfword
counter scored 250. The first full native source/context/profile cohort matched
129 rows while retaining the genuine signed-halfword role. The result therefore
does not show that narrowness alone repairs the old frontier. Accessed calls
were audited using donor declarations and native argument consumption; callback
width metadata alone is not used to invent an invocation signature.

## Saved verification

| Function | Applied exact trial |
| --- | --- |
| `func_800021F0` | `df39aecfc6a222891ea8` |
| `func_800204AC` | `a15e7ef27123cd9f3305` |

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
