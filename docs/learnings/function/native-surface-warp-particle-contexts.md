---
title: Native surface warp and particle cohorts retain real contexts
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
| `func_80024CA0` | 211 | 1 | `9515ff736d7c2f0c4dd5f9079fda5a0858ae24a1b0a06fe20789b85d9b4e55ba` |
| `func_80025C3C` | 241 | 1 | `d0f93a527694db631ddcab06c59e40fbe55af9830d95b60fdccc12a4f00add64` |
| `func_8002D718` | 254 | 2 | `dc114322a9d143bc23cd90a0b9be3580884ae64a75fbaddf1edca806cef502c4` |
| `func_8002EDCC` | 142 | 2 | `4b809d9db0b253ea60e3e8969bbf30a47fd4ca272b0906b64b656362e129e3a0` |
| `func_80037B70` | 99 | 2 | `b2631275ce35afe57574bd271923c8b79bfb2b206f4481ece7376d9c40f7a0e2` |

Profile 1 (IDO 5.3):

`-O2 -g0 -mips1 -32 -Wab,-r4300_mul -non_shared -G 0 -Xcpluscomm -fullwarn -nostdinc -woff 624,649,838,712,516,513,596,564,594,709,807,835 -D_LANGUAGE_C -D_FINALROM -DNDEBUG -DF3DEX_GBI`

Profile 2 (IDO 5.3):

`-O2 -g0 -mips1 -32 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Brush surfaces use real records and linked table extent

`func_80024CA0` is `R_RenderBrushPoly` in `src/r_surf.c`. Actual 64-byte texture,
40-byte texture-info and 48-byte surface records, honest pointer-only opaque
pointees, the existing Gfx cursor/cache and authentic old-F3DEX texture macros
express animation, ordinary/sky/water branches and lightmap setup. Every local
is consumed. The owning source defines a seven-word DXT lookup at the linked
location: all seven words were independently checked against the owned ROM,
and its genuine initialized extent is 28 bytes. Alignment after it is not an
eighth array element. No BSS or alternate table ownership was introduced, and
no table values or ROM bytes are published here. The first native cohort matched
211 rows, after an open draft at 13438; initialized extent and instructions were
both checked.

`func_80025C3C` is `BuildSurfaceDisplayList` in the same file. The full native
model/edge/vertex/surface context, real current-model extern, consumed vector and
wrapping roles, signed edge endpoint selection and actual vector-dot grouping
are retained. The caller's allocated polygon is serialized as a signed-short
count followed by five shorts per vertex. Texture-dimension scaling, floor and
integer correction follow the real native precision/order.

The first complete source generated the native instruction shapes but left two
unresolved calls to the donor's floor name, scoring 300 as a linking diagnostic.
The actual already-matched helper is `mathFloor` at `func_8003F5F8`, with float
argument and return. Renaming only that linked symbol produced the 241-row exact
source identified above. This is symbol/contract authentication, not evidence
of a new arithmetic rewrite or compiler optimization.

## Screen warp requires the selected SDK branch

`func_8002D718` is `D_WarpScreen` in `src/r_warp.c`. Six used row/phase/offset/
framebuffer roles, real two-buffer view, signed selector, double clock and
128-word integer sine table accompany complete genuine SDK types/macros. The
native three-scanline stepping and scissored texture rectangles are retained.
Valid phase casts, framebuffer indices 0/1 and generated small sine offsets
remain required; the existing tables/buffers are externs.

The first extraction accidentally selected the HW1 texture-load workaround,
scoring 10544 with unresolved helper names. Selecting the actual non-HW1 SDK
branch and its real token-pasted dependencies, with body unchanged, matched all
254 rows. The first full output was overwritten; a deterministic source
reconstruction and surviving diagnostics do not constitute the original full
receipt. No fake helper mapping was used. Earlier 6980 conceptual SDK work was
a different source/context, not this control.

## Lava particles and contents color retain real roles

`func_8002EDCC` is `R_LavaSplash` in `src/r_part.c`, not BlobExplosion. Genuine
48-byte particles and externally owned active/free heads accompany actual RNG,
in-place length-returning normalization and scale contracts. The real used
third loop, returned length and vector declarations are preserved; random speed
is consumed inline rather than introduced as an unused velocity local. No pool
or ownership guess was added. The previous 12-score canonical source already
had that loop and correct contracts, so loop restoration was not repeated as
an isolated control. The first complete native cohort matched 142 rows.

`func_80037B70` is `V_SetContentsColor` in `src/view.c`. Its sole consumed color-
shift pointer uses full native client/shift/entity/leaf context, including signed
contents and signed-halfword death state. Water, solid and default branches,
single-client fill commands, fade predicate and actual physical-address macro
remain intact. The menu callback is compared with null, never invoked here;
no invocation signature follows from that comparison. Real two-buffer indexing
and complete old-GBI Gfx closure replace manual packet guesses. A prior 1310
trial used partial views and another source; the first full native cohort
matched all 99 rows. No universal aliasing, malformed-state or data-race safety
claim follows from those exact bytes.

## Saved verification

| Function | Applied exact trial |
| --- | --- |
| `func_80024CA0` | `c9bd1ad934e202cd97c6` |
| `func_80025C3C` | `4d2b3e90539aea7bdbbe` |
| `func_8002D718` | `8c2819f2da2d3dd0ac40` |
| `func_8002EDCC` | `5b9b5edda2e09e767733` |
| `func_80037B70` | `15015bebf1e919a51ebf` |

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
