---
title: Native save decoder functional interoperability evidence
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
| `func_80039F34` | 241 | 1 | `db7121095897c26f7df8344f0c15d66c496a8d9acd40d3c96cd6c3444975bdb8` |

Profile 1 (IDO 5.3):

`-O2 -g0 -mips1 -32 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Existing routine and validation remain unchanged

`func_80039F34` corresponds to `M_DecodePassword` in `src/m_password.c`.
The complete existing body and validation conditions were retained, with only
linked function/global/helper names adapted. This work verifies functional byte
correctness and interoperability of that routine. It introduces no format,
payload or security change and makes no security-strength claim. No format
payload, conversion algorithm or input-generation recipe is included here.

The actual caller supplies a 16-byte input and ten-byte output. Native consumed
arguments establish a two-argument routine: an incoming third register is
overwritten before the three-argument copy helper call. It is not an extra
formal parameter. Genuine consumed automatic storage and scalar roles remain
unchanged; no artificial array, qualifier or unused local was added. The real
existing ten-word lookup remains externally owned and mutable, with no new data
object or invented const qualification.

Historical profiles on the old draft scored 6893 under IDO 7.1 and 6788 under
IDO 5.3; those are not tests of this complete source. The single complete native
source/context/profile cohort matched all 241 rows, including unchanged body
validation. This does not isolate local grouping, table declaration or compiler
version as the reason. Exact equivalence here neither weakens validation nor
establishes a new malformed-input or security guarantee.

## Saved verification

| Function | Applied exact trial |
| --- | --- |
| `func_80039F34` | `01608a86ef568f31f0c6` |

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
