---
title: Six native rendering and input context cohorts
kind: function
compiler: IDO 5.3 -O2 -mips1 (complete per-function flags below)
evidence: verified
date: 2026-12-31
---

The complete community native-reference cohorts below come from
[jnmartin84/quake-64, pinned commit 6951f2455d0c70eb6bb5527851bfb13ebafe952a](https://github.com/jnmartin84/quake-64/tree/6951f2455d0c70eb6bb5527851bfb13ebafe952a).
Target-image correspondence was independently verified. Community source is not
proof of the original author's C. No game C, instruction listing, ROM words or
audio content is included here. The reference cache remained read only.

Each final source/profile was independently normal-judged, recorded by exact
compiler-experiment trial and saved by trial ID. Read-only checks verified both
source hashes, shared header and compiler snapshot; independent saved-diff
rereads verified every instruction row. Claims and the owned batch holder were
released and removed. Whole-context matches do not isolate a single flag,
declaration or compiler-pass cause.

All six use IDO 5.3; the full flags for each group are:

`func_8002E028`, `func_8002E744`:

`-O2 -g0 -mips1 -32 -Wab,-r4300_mul -non_shared -G 0 -Xcpluscomm -fullwarn -nostdinc -woff 624,649,838,712,516,513,596,564,594,709,807,835 -D_LANGUAGE_C -D_FINALROM -DNDEBUG -DF3DEX_GBI`

`gfxBeginFrame`, `func_8002D3BC`, `func_8002640C`:

`-O2 -g0 -mips1 -32 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

`func_80033CC4`:

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

| Function | Exact trial |
| --- | --- |
| `func_8002E028` | `2519eb2f2b83648616b4` |
| `gfxBeginFrame` | `4b3b654ef210d5856a4e` |
| `func_8002D3BC` | `a57c21f71f75a4000855` |
| `func_8002E744` | `d3e23118a8b6eda1f7d9` |
| `func_80033CC4` | `b4df6965075a0c81ee2d` |
| `func_8002640C` | `920a805be36a5bae4234` |

## Light decay and turbulence

`func_8002E028` is `CL_DecayLights` in `src/r_light.c`. Its actual 32-byte record,
16-element external light array, double clock/frame-time globals, nested control
and float narrowing are retained. The rendering unit consumes the array; it
does not invent a tentative owner definition. All 159 rows matched.

`func_8002D3BC` is `R_InitTurb` in `src/r_warp.c`. Its one used loop index,
two counted loops, exact double expression, float sine-helper ABI, signed
scaling and existing 64/128-element external tables are preserved. All 92 rows
matched. Earlier cursor/end/angle forms were different cohorts; no isolated
constant-spelling cause is established.

## Frame acquisition uses the game context

`gfxBeginFrame` is `I_ClearFrame` in `src/i_main.c`, using the actual 64-byte game
task, byte microcode pointers, graphics data pointer and three-row command,
vertex and matrix pools. A returned owned task is acquired before typed
indexing; the producer supplies three real task records. Framebuffer side is
zero/one, and six commands fit the existing per-task command capacity.
The framebuffer and signed depth-buffer address expressions retain native
unsigned 32-bit address arithmetic, not out-of-bounds C pointer subtraction.
The record, reset chains, types, counter and profile form one complete cohort.

## Particle ownership: distinguish initialized data from BSS

`func_8002E744` is `R_ParticleExplosion` in `src/r_part.c`. The actual 48-byte
particle record, free/active-list transitions, nested used loop roles, double
clock and zero-argument random calls are retained. All 93 instruction rows match.
The same native unit owns a writable eight-entry ramp and two list-head pointers;
only those referenced genuine definitions are retained.

Instruction equality alone does not verify these definitions. All eight ramp
words and its boundary before the next initialized array were independently
read from the target. Native loads/stores, same-unit initialization and BSS
boundaries identify two separate, nonoverlapping four-byte list-head objects,
with the next untouched word kept distinct. BSS is not ROM data: initialized-
data checking skips SHT_NOBITS. No claim is made that BSS pointer bytes were
verified against ROM.

## Input response and corrected alias shading word

`func_80033CC4` is `M_ButtonResponder` in `src/m_main.c`: signed packed-axis
conversion, native deadzones, button updates and upper-halfword result. Its
complete native declaration/control body is the evidence; this numeric helper
contains no SDK packet object to invent.

`func_8002640C` is `GL_DrawAliasFrame` in `src/r_main.c`, with complete model
context, original used scalar roles, command stream and authentic old-GBI
macros. Its native vertex extent is 16 bytes with a word color field; the texture
pointer sentinel stays a pointer. A declaration audit corrected the shared
shade-light word to unsigned 32-bit and independently rechecked zero. The final
saved source digest starts `6cde71`, not the initial candidate's `80029a`.
That concrete ABI correction must be retained; it is not an additional rendering
algorithm change or proof that the original community declaration was correct.

The reachable initialized task, particle-list and buffer domains are part of
the equivalence claim. Forged pointers, arbitrary task indices or unverified
record variants are outside the established bounds. No inline assembly,
volatile qualifier, fabricated alias, dummy local or extra object was required.

Existing type, source-order, SDK and storage-role families can cover individual
earlier steps; no generated-child success is claimed for these complete cohorts.
The contextual gap is authenticating the native counterpart and actual object
ownership, bounds and API before judging. No rule should add unused storage,
guess a callback signature from width, or infer BSS contents from ROM data.
