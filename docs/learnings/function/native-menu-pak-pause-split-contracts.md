---
title: Native menu pak pause and split-screen contracts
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
| `func_80030900` | 76 | 1 | `d6adf08ff78f174718d34062000938a8933715ce73325e211790cc60919ac59d` |
| `func_8003948C` | 226 | 2 | `706fe330995c645100185175fe3dafd454e51d7769b07356d1cedca9fa333502` |
| `func_80035748` | 152 | 1 | `eb4b1e773858dbc597d9cab5c537363bb3b7ad054d8b4c7f4fb4c120000b3633` |
| `func_800359D8` | 108 | 1 | `9cc0bca2aded3e81bb7d4ea6ece00af443152556640c91855a819990074ff714` |
| `func_800360FC` | 118 | 1 | `b6129511dfa439e02d0f78ecb13ae803f7e5b9e2cfd2732f0498f48ef8eb3f59` |

Profile 1 (IDO 5.3):

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

Profile 2 (IDO 5.3):

`-O2 -g0 -mips1 -32 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Splash and pause use typed MiniLoop callbacks

`func_80030900` is `D_SplashScreen` in `src/d_screens.c`. The real body has no
locals. Authentic MiniLoop returns an integer and takes start(void), stop(int),
integer ticker(void) and drawer(void) callbacks; the menu action is a separate
void callback. Actual byte controller pattern and word state accompany the
warning/pak/manage/load/legal sequence. The prior 1122 source chain and rejected
180 volatile diagnostic did not authenticate volatility. The first unchanged
native cohort matched 76 rows without a manufactured callback home or local.

`func_800359D8` is `M_RunPause` in `src/m_main.c`. Its one used integer index,
actual integer loops, full 168-byte client/user-command/shift context and real
MiniLoop/helper contracts replace partial byte views and snapshot locals. An
entity remains pointer-only opaque here. Previous controls scored 6942, 860 and
530. A mechanical symbol remap initially changed a member declaration and
failed compilation; correcting that mapping, without a new source hypothesis,
produced the 108-row exact cohort. No stale callback argument or return-register
trick was retained.

## Split-screen text has an authentic literal and real buffer

`func_8003948C` is `Sbar_DrawSplit` in `src/sbar.c`. Exactly five genuine automatic
roles are retained: two coordinates, a 12-byte decimal buffer, consumed length
and color. The buffer covers signed 32-bit decimal representation with sign and
terminator. Complete client/entity types retain actual signed-halfword ammo
and frags; helper consumers establish four-argument picture and colored-string
calls and integer-to-string's returned length. The genuine centered text,
thresholds, borders and old-GBI fill/state commands remain the whole cohort.

The only literal text data is the authentic invulnerability display string
`666` with its terminator. The object section's 16-byte extent includes compiler
section padding; it does not establish a 16-byte authored string or authorize
new filler storage. Image records are only passed by pointer, so no full image
payload extent is claimed. The older partial-context trial scored 3360; the
first complete native cohort matched 226 rows. Unused entity callback members
provide no invocation-arity proof.

## Pak formats and corrected rumble arrays

`func_80035748` is `M_LoadPakDrawer` in `src/m_main.c`. Real 12-byte code and
32-byte text arrays plus used row/index locals accompany the actual eight-row
loop. Native pak data has a 0x240-byte format extent with a genuine reserved
byte, rather than an invented padded view; an allocation of 0x300 bytes does
not enlarge that format. The real four-entry skill table relies on valid
decoded data. Decode/copy/text/character/frame/image contracts follow actual
helper declarations. The old 40-score reconstruction used another view and an
extra end local; the first full native cohort matched 152 rows.

`func_800360FC` is `M_RumblePak` in the same file. Its two genuinely used integer
roles and per-retry read of the real enable mask preserve native behavior;
no stale captured mask or inverted guard survives. The first zero had an
incorrect four-element extern array declaration and was frozen unpublished.
The owner in `src/i_pak.c` actually defines two elements. Correcting that extent
and rechecking retained score 0; the final b6129511 source above is this corrected
version. Exactness alone had not proved the old extent. Gameplay's supported
two-client domain bounds accesses; the four-channel controller API is not
proof of a four-element rumble array. No artificial storage or qualifier was
needed for either exact result.

## Saved verification

| Function | Applied exact trial |
| --- | --- |
| `func_80030900` | `477b802f99f0d35cbc3c` |
| `func_8003948C` | `eaddcd57d093e663aea8` |
| `func_80035748` | `99fff1f3e8671d42d8ab` |
| `func_800359D8` | `732ed5d4c452e1ee4b94` |
| `func_800360FC` | `08305c97f182354db044` |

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
