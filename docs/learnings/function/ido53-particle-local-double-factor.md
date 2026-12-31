---
title: IDO 5.3 particle renderer uses a shared double factor and declaration homes
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-31
---

**SAVED / INDEPENDENTLY VERIFIED.** On 2026-12-31, a fresh owned compiler trial returned EXACT, and one ordinary suggestion reverified and saved the exact source, header and function-specific compiler profile together. Root independently confirmed `matched`, best score 0 and all 450 instruction rows equal. A separate audit of all 1,384 saved sources reported no errors and included this exact source hash. The original record in PR #10864 described the earlier local-only stage; this follow-up updates publication status without changing the measured experiments below.

The function is `renderParticles`, native `func_8002F968`, address `0x8002F968`, unit `main`, in the user-owned Quake project. The exact profile is IDO 5.3:

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

The supplied baseline was a native re-expression of the drawing code, informed by the public WinQuake particle routine and installed official old F3DEX SDK macros. It is not a claim to have recovered the original source text. Particle records are 48 bytes; genuine aligned Gfx and Vtx unions have sizes 8 and 16. No game C, ROM bytes or assets are included in this entry.

## What changed

The baseline used an integer additive 4 in a mixed double expression, while coordinate products used literal double 4.0. Changing just that additive operand to explicit double 4.0 measured 1862 → 312. The duplicated double materialization and extra F30 save/restore disappeared, and all native instruction offsets aligned. The visible result supports a code-generation observation about these two spellings in this case; the underlying compiler pass has not been inspected, so constant-identity/lifetime explanations remain hypotheses.

The native unsigned halfword palette load feeds ordinary 32-bit mask/shift expressions. Changing the local holding that value from u16 to s32 preserved its loaded value and existing integer promotions, and measured 312 → 192: all register-allocation differences disappeared. Reading the palette before all three coordinate calculations, rather than after them, measured 192 → 12 by correcting five scheduled positions. Moving it before only the third calculation was invariant. These are measured source-shape effects, not a general permission to reorder potentially aliasing memory operations.

At 12, every instruction, register, literal placement and instruction order matched. The remaining fields were the frame allocation/release (`0x108` versus target `0x110`), orientation-vector homes (`0xF8`/`0xEC` versus `0xE8`/`0xDC`) and a residual-count home (`0xC4` versus `0xC8`).

A genuinely used local double factor initialized to 4.0, read by the scale addition and all three coordinate products, measured 12 → 10. It introduced no instructions and restored the target 0x110 frame. The factor is an arithmetic input, not an unused local inserted to occupy eight bytes. Its home effect is measured for this source/profile; neither the original variable name nor a universal compiler allocation rule is established.

The final edit moved the existing vertex/coordinate/palette/color declarations before the orientation arrays. An earlier controlled edit had already measured the resulting 24-byte displacement, so this corrected the array homes from 0x100/0xF4 to 0xE8/0xDC after the factor restored the frame. Ordering the used residual-count declaration before the vertex-count declaration corrected the residual home from 0xC4 to 0xC8. Together these edits measured 10 → 0. No unused local, fake extern, pool, padding, stale argument or uninitialized behavior was used. The two declaration moves were measured as a combination; their final individual scores were not isolated.

## Measured source chain

All continuation compiler operations below were sequential through the session two-lease gate. Each candidate was frozen at its own private filename. The profile above applies unless the row says `-g3`; that control used `-g3` plus the complete profile, not appended conflicting ISA flags. The baseline is inherited evidence; controls 1–11 are this continuation.

| Control | Score | Change/result |
| --- | ---: | --- |
| supplied full SDK | 1862 | Historical local IDO 5.3 result; no fresh baseline compile. |
| 1 | 312 | Use an explicit double additive literal; duplicate double materialization and F30 saves disappear. |
| 2 | 312 | Move existing geometry locals before the orientation arrays; their homes move by 24 bytes, without fixing the frame. |
| 3 | 192 | Promote the palette local from u16 to s32; all register differences disappear. |
| 4 | 192 | Read the palette before only the third coordinate product; invariant. |
| 5 | 2294 | Reuse raw coordinate scalars before the distance calculation; reject changed FPR lifetimes and frame. |
| 6 (-g3) | 2322 | Add -g3 to the full replacement profile; reject reordered code. |
| 7 | 194 | Give the two drawing loops separate used indices, with geometry declarations grouped first; reject extra home differences. |
| 8 | 12 | Read the palette before all three coordinate products; every instruction/register/order matches, leaving stack fields. |
| 9 | 247 | Keep the initial vertex base in a used local; reject because the native code reloads the global after the loop. |
| 10 | 10 | Use one real double factor in the addition and three products; frame size becomes exact. |
| 11 | 0 | Apply the measured geometry declaration grouping and order the used residual-count declaration before the vertex-count declaration. |

Each row is identified by its complete source SHA-256 below. Private basenames preserve the mapping to full sources and full diff logs retained outside the repository. The `-g3` row deliberately repeats the same source hash under a different profile.

| Control | Private source basename | SHA-256 |
| --- | --- | --- |
| supplied full SDK | `renderParticles-full-sdk.c` | `b64efa83051e25747d2bfd25edf94cd3bf893c848fef5d583a67e687f9e71973` |
| 1 | `renderParticles-explicit-double4.c` | `9aa360ddb777bbf11a7a0368fee6392bea3d9b18f90014e3adbd23f28e2a52b8` |
| 2 | `renderParticles-geometry-homes.c` | `0ce362b38904ed1d0d1a382ede684bf4234f23adb7a983a0155e1b54eafc37db` |
| 3 | `renderParticles-promoted-palette.c` | `30989e9cda0e36c4876bcddc396e5c7d077432874865ec77e06b743616675cd7` |
| 4 | `renderParticles-palette-before-z.c` | `fe20607b8f6097f28b9124c1ec6d9c09d9a51fa82128416546e301446ea532ad` |
| 5 | `renderParticles-raw-origin-reuse.c` | `5efd47d07565156d5b7495f9d3dab1e7108d07140e3d341295635b7657442e8e` |
| 6 (-g3) | `renderParticles-promoted-palette.c` | `30989e9cda0e36c4876bcddc396e5c7d077432874865ec77e06b743616675cd7` |
| 7 | `renderParticles-distinct-loop-indices.c` | `92546fc25a150823dec0b83a8c301f3b9fa804fd08b9dff04b8cb581b229dfab` |
| 8 | `renderParticles-palette-before-coords.c` | `a7f9ad57443f35e6aec21c512ad2cab7566d817feee3e2e1f5503a6fda0e422c` |
| 9 | `renderParticles-retained-base-homes.c` | `8320bc95bb0d0e9c5c7c334ec0e4df25a05757fac224b41d67dcbb96d49a6be0` |
| 10 | `renderParticles-shared-coordinate-scale.c` | `d1bb3b79c39f2d6684ce9a62e7264fb1db3384c26a53fdba27dcb65cdfb136b3` |
| 11 | `renderParticles-derived-frame-homes.c` | `43f99acdc4062572afb2c6be92ad58961293ced2b220d4233b4551bd1cc289c5` |

Other inherited controls: the supplied full SDK source under IDO 7.1 with the same complete flags scored 3583. A scaled position-vector aggregate under IDO 5.3 scored 8950 and was rejected; its source `renderParticles-position-vector.c` has SHA-256 `d8b34f08112bc0babf16abb1cb1a862c6808e9fa3b8805b9692d9e5a5195715d`. Neither was rerun in this continuation.

## Identity and literal verification

- Final source SHA-256: `43f99acdc4062572afb2c6be92ad58961293ced2b220d4233b4551bd1cc289c5`.
- Target 1800-byte function SHA-256: `95bb59043d54c6d255811857da693fcadeae17d5b9f271a6ca0d6a6a0da48fb4`.
- Shared header SHA-256: `0b6af21b846a713f276f53a802682475e3e3c119fafce9f29b6ce40901224b43`.
- Local terminal result SHA-256: `bc2151a7635df78cb36e087cb0a1483b2f8c33824c47bae4618a6c9b4bb4e955`.

The exact score came from the app's attach-only ROM judge via `fast_judge.py`, including ordinary linking and data checks. Root then independently compiled the final source under the exact profile and confirmed score 0/byte-identical. The original local fast-judge run retained its complete diff but did not retain an exact ELF; do not infer one from the earlier retained IDO 7.1 object.

Publication used fresh diagnostic trial `bf40de63b481cb4ff216`, whose stored source and header hashes matched those above. The single suggestion completed successfully after 78 seconds; the supported client collected the same pending call rather than launching another submission. Read-only saved state confirmed source content key `43f99acdc4062572afb2c6be92ad58961293ced2b220d4233b4551bd1cc289c5`, status `matched` and best score 0. Both the older owned session and the publication session were revoked and removed, with no claim left. Neighbouring compiler settings were unchanged.

Root's independent saved diff contains 450 rows, zero unequal rows and no error; its private `diff.json` has SHA-256 `2e226c4f18af53f86645520b647bce6cef3898fc2c77852b0c52825f67a40c5c`. This is saved-state verification in addition to the independent local compilation above.

Actual native literals are float 1.3, double 0.02 and exact 4. The unresolved anonymous 1.3f diagnostic in the 1862 baseline disappears at 312 once instruction positions align; the existing fine-grained linker then places it. A proposed anonymous-literal fallback investigation was therefore not needed for this match and must not be described as its fix. There is no compiler/literal-pool workaround in the exact C.

## Repair audit and limits

This is one locally verified function. The individual spelling, palette-type and scheduling controls above are observations with measured comparisons, not a generated-repair regression proof. The final declaration grouping is a measured combination, not evidence for trying arbitrary declarations or adding storage until a frame fits.

The audit of pinned decomprepair 0.6.716 found nearby families:

- `float_literal_locals` materializes f32-suffixed literals stored after a call; it does not recognize a shared double arithmetic operand in a loop.
- `target_float_literals` rewrites toward target single precision, which is the wrong direction for these native double products.
- `double_literal_global` replaces a backed readonly double global with its actual literal; it does not introduce this shared local.
- `float_constant_loop_pin` addresses GCC loop pinning through volatile locals, a different shape and compiler.
- `allocation_lever` and `priority_tie_declaration_order` already provide nearby ordering moves; this case is not justification for another generic declaration-shuffle family.

A scoped extension for a real shared double arithmetic factor was queued as repair request `1798724937-3003`, with private 12-point before/exact after sources and the full evidence. Filing used `--anyway`, deliberately skipping the automatic compiler preflight after exactness. The audit did not exhaustively execute every existing family or prove that no existing chain reaches the same result.

An unrestricted JSON numeric regex would not prove the expression's existing double conversions, lexical binding or the safety of sharing a local. A builder should first reuse existing typed/scope analysis, then extend the nearest family with explicit rejection of integer/single-only arithmetic, rounding changes, macros, shadowing, volatile/address-taken operands and initializer-order changes. No repair rule, Rust module, library release or dependency pin is claimed here; only the function-specific save described above was applied. The factor-only child scores 10; only the recorded used-declaration grouping reaches 0.
