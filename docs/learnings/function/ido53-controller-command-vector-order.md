---
title: IDO 5.3 native controller command copy and public vector order
kind: function
compiler: IDO 5.3 -O2 -mips1
evidence: verified
date: 2026-12-31
---

**Saved and independently verified.** Quake's `func_80046808`, the native counterpart of `SV_ClientThink`, matches all 116 instruction rows under IDO 5.3 with:

`-O2 -mips1 -G 0 -non_shared -Xcpluscomm -Wab,-r4300_mul -woff 649,838,712`

The ordinary app save recorded score 0. Independent verification confirmed all 116 saved rows, both full source hashes, the header and the function-specific profile. The inherited saved score was 3145; the local comparison began by reproducing an older durable MIPS1 diagnostic at 175.

- Best and matched source SHA-256: `e2b606d2b5fb3ca4bf5c232eb875813ad7f3b54adb00f68c18045a6527c800d6`.
- Header SHA-256: `0b6af21b846a713f276f53a802682475e3e3c119fafce9f29b6ce40901224b43`.
- Fresh exact app trial: `0fa3f81eb1a495299552`.

## Prove the native command before using the public counterpart

[The official SV_ClientThink](https://github.com/id-Software/Quake/blob/bf4ac424ce754894ac8f1dae6a3981954bc9852d/WinQuake/sv_user.c) establishes the routine's role and control flow. The native controller command differs from the desktop `usercmd_t`. The matched controller builder and native movement readers establish a real 40-byte record: yaw and pitch deltas, forward/side/up movement, current actions, previous actions, previous input, a digital-pass flag and a magnitude. The five movement/angle values and magnitude are floats; the remaining fields occupy words. Its source object starts at client offset 12; the player index is independently read at offset 4.

The native actor has compact fields and halfword movement/fixed-angle selectors. Explicit native field offsets preserve those accesses without guessing intervening members. The frame contains an actual three-float angle vector. The movement helpers take no arguments; the roll helper takes two vector pointers and returns a float. Existing project symbol names alone do not establish these roles.

## Separate source and compiler effects

Each row below used the ordinary exact judge with full diffs and source/header hashes retained privately.

| Control | Compiler/profile | Score |
| --- | --- | ---: |
| Reproduce the older durable source | IDO 7.1, full MIPS1 flags above | 175 |
| Replace the opaque word payload with the proved command and precise helper prototypes | Same | 175 |
| Add `-g3` to that typed control | Same plus `-g3` | 675 |
| Restore public `VectorAdd` operand order: view angles before punch angles | IDO 7.1, original full flags | 115 |
| Keep that exact C unchanged; select IDO 5.3 | IDO 5.3, identical full flags | **0** |

The record/prototype cleanup supplies semantic evidence but has no isolated score benefit here. Restoring all three vector sums removes six operand-address differences. Under IDO 7.1, the remaining 23 differing register occurrences begin in the aggregate copy and continue in later temporaries; instruction count, opcodes, addresses and frame already agree. IDO 5.3 uses `$at` for the copied words and the native loop-bound register, and closes all remaining differences on the same source. This isolates a compiler-version effect on the complete function, without identifying a particular compiler pass. Older profile searches had already ranked IDO 5.3 near exact, so this was not its first identification.

The related [12-byte copy observation](../finding/ido53-12byte-struct-copy-at-t9-regalloc.md) also distinguishes IDO versions by aggregate-copy register allocation. This case adds evidence for a real 40-byte controller record; neither case establishes a universal signature.

## Existing repair coverage

A pure source-generation audit, with the native repair core disabled, showed that existing `commute_factor` reaches the exact manual vector-order source in three successive steps (new child counts 3, 3, 1). The app's existing `opt_levels.twin_profiles` already offers the sibling IDO version with the same flags. No new rewrite is justified.

The audit did not execute automatic lane scheduling, budgets or combined source/profile traversal, so it does not establish an automation regression or an end-to-end automatic match. No game C, ROM bytes or assets are included here.
