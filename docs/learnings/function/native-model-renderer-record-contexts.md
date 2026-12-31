---
title: Five native model and renderer record contexts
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

All use IDO 5.3. `func_8002BE04` and `func_8002C418`:

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

`func_80026CB4`, `renderEntities`, `func_800381E8`:

`-O2 -g0 -mips1 -32 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

## Loading preserves stream and rounding order

The 75-instruction `func_8002BE04` is `Mod_LoadSurfedges` in `src/model.c`.
Its real length/count/index, input/output pointers and allocation mark retain
native declaration order. The same output pointer is reused for high allocation;
an old permanent-pointer or volatile alias is not part of this body. Complete
model context and actual allocation/read contracts accompany the source.

The 79-instruction `func_8002C418` is `Mod_LoadAliasModel` in the same unit.
Only the genuine header pointer and index are needed. Loading precedes the alias
model guard. Unsigned byte-bound conversions remain; initial products are float,
compound adjustment uses the native double literal, and maximum adjustment
reads the newly stored rounded minimum. A symmetric rewrite loses that order.
The actual two-argument lump loader and address handle are retained, not wrapped
in an invented object.

## Rendering entities differ from game entities

The 122-instruction `func_80026CB4` is `R_DrawAliasModel` in `src/r_main.c`.
Actual pose/time roles and matrices accompany the complete model, alias and
56-byte renderer entity. Shade-light and the light-query result are unsigned;
extradata, matrix and rotation contracts were checked. The alias-frame helper
has three arguments: an old apparent fourth argument is overwritten by the
callee before read. Authentic matrix commands advance 64 bytes.

The 294-instruction `renderEntities` is `R_DrawEntitiesOnList` in that unit.
It needs the real model enum and SDK packet context. The 56-byte renderer entity
is distinct from the 720-byte game entity used for player health. The second
visible entity is real array indexing, not an invented adjacent object. Buffer
pointer differences, continues, viewport and task setup remain intact. A
missing-enum preparation parse failure is not an instruction comparison; the
first compilable complete context matched.

## View clamping has a narrow access domain

The 56-instruction `func_800381E8` is `V_BoundOffsets` in `src/view.c`.
It retains one used entity pointer, native entity/view types, exact comparisons
and float constants. Only origins are consumed; unused callback members prove
no arity. Strict comparisons preserve the native non-clamping NaN path. No new
local, field, cast or artificial extent is needed.

## Saved verification

| Function | Exact trial |
| --- | --- |
| `func_8002BE04` | `6ccb64513df315888f1d` |
| `func_8002C418` | `03611d7ea4043286df3d` |
| `func_80026CB4` | `147f74a753f2139a74bb` |
| `renderEntities` | `6e2c04ce7677f6ea2a4a` |
| `func_800381E8` | `eb09f4cf596a6151cd77` |

Each exact trial was applied by trial ID and recompiled by the ordinary save.
Read-only checks verified both saved source digests, the expected shared header
and each full compiler snapshot. An independent saved-diff reread confirmed
every row equal for each function above. Claims and the owned batch holder were
released and removed.

Existing type, macro, role-reuse and source-order families may cover individual
steps; no generated-child success is claimed for these complete cohorts. The
gap is authenticating the actual counterpart, declarations, contracts and bounds
before judging, rather than guessing them from names, addresses or pointer width.
