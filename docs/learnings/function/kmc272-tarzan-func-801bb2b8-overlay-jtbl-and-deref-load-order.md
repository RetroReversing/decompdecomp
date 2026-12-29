---
title: "KMC 2.7.2 overlay jump table from ROM and dereferenced load before member load (tarzan func_801BB2B8)"
kind: function
compiler: "gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2"
project: tarzan
function: func_801BB2B8
score: "21338 -> 25 -> 0"
repairs: [member_load_after_deref_load]
evidence: verified
date: 2026-12-29
---

# KMC 2.7.2 overlay jump table from ROM and dereferenced load before member load (`tarzan` `func_801BB2B8`)

- **Function**: `func_801BB2B8` (`code_80240000_D1E20`, VRAM `0x802429A8`, ROM `0xD47C8`, 300 instructions)
- **Compiler**: `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2` (unchanged)
- **Score**: `21338 -> 25 -> 0` (exact byte-identical match in app, revision `438da7b5e08162492c34`)

## Root cause of the 21338 stall

The overlay `code_80240000_D1E20` shares VRAM `0x80240000` with other overlays. In `func_801BB2B8.s`, the 9-case switch loads from `jtbl_802478B0`, which the draft resolved against a colliding symbol (`func_80247728_code_80240000 + 0x188`) containing MIPS instructions instead of jump-table words. m2c therefore truncated all 9 switch cases, and earlier sessions stalled at 62878 / 21338.

Reading `rom.z64` directly at the overlay's own ROM base (`0xD1E20 + 0x78B0 = 0xD96D0`) recovered all 9 jump-table entries:
`0x80242b48`, `0x80242b84`, `0x80242e18` (empty `case 2`), `0x80242c98`, `0x80242d08`, `0x80242d64`, `0x80242d88`, `0x80242db0`, `0x80242dd8`.

Overlay jump-table resolution in m2c/drafting was already queued in the repair queue (`1798539914-798b`, `1798557255-2512`).

## Decisive edits

1. **Adapt matched overlay twin `func_801BCAF0` (70% similar, same overlay) with the real 9-case switch from `rom.z64`**: `21338 -> 25` (5 regalloc rows: `move $s0, $v0` saving `applyActorCommand`'s return value was deferred into the delay slot of `jal isTouchingPlayer`, shifting `trackPathTable` from `$a0` to `$a1`).
2. **Swap `progress` and `pathLength` loads**: moving
   `pathLength = *(s32 *)((s8 *)(pathEntry + ((PathEntry *)pathEntry)->offset) + 8);`
   ahead of
   `progress = ((EnemyBody *)body)->progress;`
   matched `func_801BCAF0`'s statement order and scheduled `move $s0, $v0` before `sll $v1, $v1, 2`, freeing `$a0` for `trackPathTable`: `25 -> 0`.

## Failed / neutral single-function probes (from 25)

- `extern s32 * volatile trackPathTable;`: 25
- `extern volatile s32 trackPathTable;`: 25
- `s16 actionResult;`: 225
- `u16 actionResult;`: 25
- `s16 applyActorCommand(...)` / `u16 applyActorCommand(...)`: 480 / 325
- `&trackPathTable[index]` pointer forms: 40
- `if (isTouchingPlayer(body))` / `if (actionResult & 0xFFFF)`: 25
- `inline_path` (no `pathEntry` temp): 0 (also matches)

## Repair

- Landed JSON rule `member_load_after_deref_load` in `RetroReversing/decomp-repair#8206` (checked with `decomprepair rules check` and positive/negative cases; `adjacent_word_load_swap` and `adjacent_local_assign_swap` produced 0 improving children on `cand1.c`).
