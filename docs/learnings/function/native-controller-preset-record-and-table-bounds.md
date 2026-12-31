---
title: Native controller presets retain real records and table bounds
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
| `func_80033284` | 254 | 1 | `eb508b2cb76aa9fe34627fcc856253c2acaf20c80a26ffa20f52305968e0328b` |
| `func_8003367C` | 173 | 2 | `ff68396ac567d8def582f70950b31206ec294e7ab731b082ab49dad3a9395f26` |

Profile 1 (IDO 5.3):

`-O2 -g0 -mips1 -32 -Wab,-r4300_mul -non_shared -G 0 -Xcpluscomm -fullwarn -nostdinc -woff 624,649,838,712,516,513,596,564,594,709,807,835 -D_LANGUAGE_C -D_FINALROM -DNDEBUG -DF3DEX_GBI`

Profile 2 (IDO 5.3):

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Ticker uses actual owning declarations and action bounds

`func_80033284` is `M_ControlPadTicker` in `src/m_main.c`. Its native body has
no locals: no cursor temporary, unused frame object or cached-button workaround
was introduced. The actual menu has 18 rows, consisting of the preset selector
and 17 input rows. A control map has 17 signed-word actions and a 68-byte extent;
seven mutable default configurations represent custom plus six presets. Real
button/sound constants and helper contracts retain native semantics. The copy
helper takes destination, source and signed-word count; a stale fourth argument
from the draft is omitted.

The selected control-map pointer is initialized by the actual menu-start
routine. Cursor range 1 through 17 bounds the action index, selector 0 through 6
bounds the preset row, and valid action indices address the real action table.
These are native menu-state domains, not arbitrary corrupted-state safety.
Complete real owning declarations retain used global words, configuration
pointer, change flag and preset array rather than inferring ownership from a
single access. The old partial reconstruction scored 490 and its debug-profile
control 610; the first complete native body/context/profile cohort matched all
254 rows, without isolating ownership, reload order or flags as the cause.

## Initialized data and BSS have different proofs

All 119 preset words were independently compared with the owned ROM. Their
476-byte extent ends at the next actual array; split native row labels are
interior views of one genuine array, not overlapping candidate objects. No
preset values, ROM bytes or table payload are published here. Alignment after
an owned word was not declared as another artificial element.

A separate native global-interval audit establishes every consumed owned word's
address/width and nonoverlap, with actual owning declarations and native BSS
labels/symbol extents. The judge checks initialized data but skips NOBITS: BSS
identity and size are not claimed to be a comparison with ROM bytes. A larger
catalog label group is not permission to expand the candidate's real word.

## Drawer retains real formatted-text storage

`func_8003367C` is `M_ControlPadDrawer` in `src/m_main.c`. Its genuine index,
y-coordinate and consumed 32-byte text buffer accompany the 17-action control
record, 17-entry button-text and 16-entry action-text tables. Actual indexed
loops and edit/cursor behavior replace opaque pointer arithmetic. Image/text/
copy helpers are void, character drawing's declared integer return is discarded,
and formatted output retains the real variadic integer-returning contract.
The valid controller/action domains bound table selection.

The old 595-score source used an opaque action view and a different text-buffer
extent; a historical 593 profile probe concerned that old reconstruction.
The first complete native cohort matched 173 rows. Real buffer usage and native
source provenance justify its extent; exactness is not isolated proof that an
array-size edit alone repairs the old frontier.

## Saved verification

| Function | Applied exact trial |
| --- | --- |
| `func_8003367C` | `e037280cf82bd7bb2d8a` |
| `func_80033284` | `954610363e4634abac6e` |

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
