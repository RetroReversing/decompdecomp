---
title: Native menu and overlay routines retain real consumed roles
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
| `optionsMenuPaint` | 132 | 1 | `b1fd57b79e1f31bda42ce093f1950a4f82f8382d63456ef402abc6a85cb22d34` |
| `func_80030844` | 47 | 1 | `aacffd515b7353390e59822ab22aded8384a087e1b28333a5891cf1a562fff9c` |
| `func_80038D90` | 143 | 1 | `6882609111f5060d00f4a52878ff5433396ee3ca96a61fd50d6257000d9c6315` |
| `func_80038BBC` | 117 | 2 | `d37d374a1291b1b35f7ec51e560c8317531040c91cd40dca08ec83f3a542aa88` |

Profile 1 (IDO 5.3):

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

Profile 2 (IDO 5.3):

`-O2 -g0 -mips1 -32 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Options and legal text retain real domains

`optionsMenuPaint` is `M_OptionsDrawer` in `src/m_main.c`. The actual used x/y
locals, seven-entry selection table and seven switch cases accompany authentic
image, text, color and character contracts. No default branch or arbitrary
initialization was added to fit output; the table's valid index domain covers
the switch. Real text pointers replace guessed M2C return and pointer types.
The old 8-score draft and x-only tie did not test this complete cohort, whose
first native control matched 132 rows.

`func_80030844` is `D_DrawLegal` in `src/d_screens.c`, identified by complete
two-pass centered text behavior and the real 29-entry table. Actual consumed
integer index/height/y locals, indexed size-derived loops and text-print
contract are preserved. Existing table extent suffices; table contents are
not copied here or replaced with invented storage. Earlier pointer and cursor
reconstructions scored 1510 and 1745, while an invalid saved terminator was
withheld. The first complete native cohort matched 47 rows.

## Intermission and deathmatch use all genuine roles

`func_80038D90` is `Sbar_IntermissionOverlay` in `src/sbar.c`. Four genuinely
used integer roles represent tens, ones, minutes and seconds, accompanied by
full native globals and float completed time. Division, subtraction and digit
arithmetic remain in donor order, with the actual five-integer number-drawing
contract. A prior two-local frontier scored 2 with only a frame difference;
a staged float control scored 17. The desktop picture local was unused in this
native routine and was correctly withheld. The complete donor cohort matched
143 rows without adding padding or an unused frame-shaping local.

`func_80038BBC` is `Sbar_DeathmatchOverlay` in the same file. Its four time/digit
roles are all consumed. Real 168-byte clients, 720-byte entities and signed
halfword frag fields support the two-client overlay; native client allocation
and zeroing separately establish the client stride. Work is gated by the actual
intermission state. Float time division/truncation and signed digit arithmetic
retain their native domains and precision.

The picture-by-lump wrapper has four integer arguments and forwards the looked-up
image, preserving coordinates and color. Number drawing has five integer
arguments: native callee consumption confirms the color in the caller stack
argument home. A prior 2-score trial used another source/context/profile. The
first complete native cohort matched 117 rows. Unused entity callback members
provide no evidence about callback invocation arity.

## Saved verification

| Function | Applied exact trial |
| --- | --- |
| `optionsMenuPaint` | `d169275a5f1ba1461af5` |
| `func_80030844` | `ae6b68b70ddca737872b` |
| `func_80038D90` | `3c9f81a5d58fe5411390` |
| `func_80038BBC` | `6d7bfe1b569a5fd6d8f0` |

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
