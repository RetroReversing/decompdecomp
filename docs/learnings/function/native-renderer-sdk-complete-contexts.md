---
title: Native renderer cohorts require complete SDK contexts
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
| `drawRenderEffect` | 287 | 1 | `23302523bb629922f3e55eb5e76e145fa6c93b119c41119d67e52797d17e4ad5` |
| `drawUiTile` | 139 | 1 | `63b3ecee2b3b43b4bb94346fd5f05148623c47f9a97c52b6e85fe87c89f7d3fe` |
| `drawScreenFade` | 223 | 1 | `eb65f77c5ab07839fb98dfc72f847175b54dfcc1b78cfafbe12aaaff617933ad` |
| `func_8002D52C` | 88 | 1 | `9398502432cb93f09ea3881b0a6ea08802391bee9cbf248dd5c4a941301ebcc1` |
| `func_80024FEC` | 144 | 2 | `84623951d66b75aedb5e7d35717da165ab3d6417f19ccdca310069abb285b84b` |

Profile 1 (IDO 5.3):

`-O2 -g0 -mips1 -32 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

Profile 2 (IDO 5.3):

`-O2 -g0 -mips1 -32 -Wab,-r4300_mul -non_shared -G 0 -Xcpluscomm -fullwarn -nostdinc -woff 624,649,838,712,516,513,596,564,594,709,807,835 -D_LANGUAGE_C -D_FINALROM -DNDEBUG -DF3DEX_GBI`

## Lights, characters and complete packet macros

`drawRenderEffect` is `R_RenderDlight` in `src/r_light.c`. Its first complete
native cohort matched 287 rows. The real light record is 32 bytes, with origin,
radius, decay, expiry, color type and key; the desktop light layout differs.
The actual signed color words, float vector/trigonometric contracts, double
clock and mixed precision radial/angle expressions remain intact. The fan has
17 vertices and eight paired-triangle packets. Existing tables are externs,
not newly allocated match scaffolding. The earlier open score was 26482; a
historical 11962 under another profile is a different source/context.

`drawUiTile` is `Draw_Character` in `src/draw.c`. The real signed-word texture
lookup and cache, blank-character guards and screen bounds accompany authentic
old-GBI texture and rectangle macros. Their genuine nested packet locals and
RDPHALF definitions are retained. Its first complete cohort matched 139 rows,
after an open draft at 8750. The donor declares a signed 32-bit return but uses
bare returns and fallthrough. No return value was invented. This result applies
to drawing for side effects: the bounded audit covered 41 direct call sites
that discard the result, and does not prove indirect-call contracts or a
meaningful returned value. Valid character and coordinate domains still apply.

## Framebuffer crossfade and dependency closure

`drawScreenFade` is `M_CrossFadeScreen` in `src/m_main.c`. Its three real used
locals represent row, source and destination, with actual two-buffer pointers,
signed buffer selector and Gfx cursor. A 320-wide RGBA16 destination, primitive
alpha, clamped fade decrement and sixty four-row tile iterations retain the
native protocol. Each iteration requires seven tile-load packets and three
rectangle packets. Complete SDK Gfx types and the selected old-GBI/non-HW1
branches were used, including token-pasted combiner dependencies.

An incomplete macro extraction scored 2780 with unresolved combiner-symbol
diagnostics; it was invalid as a matching candidate and was retained as a
negative extraction result. Adding the actual missing SDK dependencies, without
changing the donor body, produced the 223-row exact cohort. The old 7905 typed
trial and other raw drafts are not tests of this complete source. This is not
evidence that approximating packet words or suppressing diagnostics is safe.

## Turbulence and genuine vertex declarations

`func_8002D52C` is `Turbulent8` in `src/r_warp.c`. Actual integer loop/coordinate
locals, table and output cursors, phase cast/mask and nested 32-count loops are
preserved with 64- and 1024-element extern tables. No table ownership change or
new global was needed. The prior typed and ownership controls tied at 350;
the first complete native cohort matched 88 rows. Runtime phase casts and
fixed-point values must stay within their native representable domains.

`func_80024FEC` is `DrawGLPoly` in `src/r_surf.c`, not a QuakeC actor routine.
The polygon has a signed short count followed by vertices at byte 2; packed
vertices are 10 bytes and the native graphics vertices are 16 bytes. Genuine
Gfx and vertex cursors plus old-F3DEX macros express the packed-copy/unroll and
triangle fan. The first complete cohort was exact, but used a size-only SDK
vertex view. A separately frozen correction replaced that view with the full
installed SDK Vtx_t/Vtx_tn/Vtx declarations and remained exact, 0 to 0. The
final hash above identifies this corrected source, not the earlier 948acf
prefix. This correction supports declaration provenance, not a measured
code-generation improvement. No native object, macro or body changed.

## Saved verification

| Function | Applied exact trial |
| --- | --- |
| `drawRenderEffect` | `954e7c95ea26f32612e0` |
| `drawUiTile` | `5af2ffaaa6d9448262ce` |
| `drawScreenFade` | `42ee5c7bed2be4fc1fcc` |
| `func_8002D52C` | `6b6e78316acabc981233` |
| `func_80024FEC` | `45e1144ac02f80e82a30` |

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
