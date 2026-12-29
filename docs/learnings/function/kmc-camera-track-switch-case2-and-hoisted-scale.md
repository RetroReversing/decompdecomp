---
title: "KMC 2.7.2: camera track switch empty case 2 pivot and hoisted scale before null guard (tarzan func_80219288)"
kind: function
compiler: "gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2"
evidence: verified
date: 2026-12-29
---

## Function

`tarzan` `func_80219288` (`code_80240000_1285A0`, 322 instructions), saved best score `16863` -> `0`.

Sibling matched function: `updateCameraTrack` (`0x801ACCE4`, 277 insns, 60% similar).

## Edit sequence

1. **Typed 11-case `switch` on `entries[camTrack->segIndex].event`** (`16863 -> 7035`): autopilot's saved best had broken `if (temp_v1_2 != 0x1)` chains, wrong globals, and missing cases (`0x40`, `0x80`, `0x100`, `0x200`, `0x800`, `0x1000`).
2. **Unsigned `event` (`u32`), `*(SegHeader **)&trackPathTable;`, and `if (playerHurtType != 7)` branch polarity** (`7035 -> 6060`): target uses `sltiu` for the switch compare tree, reads `trackPathTable` twice, and branches `beq $a0, 7` to the `- 0x108` arm.
3. **Empty `case 2: break;`** (`6060 -> 4280`): GCC 2.7.2 KMC's `balance_case_nodes` splits on `0x20` instead of `0x40` when an empty `case 2:` is present (the dead branch to `default` is then eliminated). Already proposed as variant 0 by `switch_empty_case`.
4. **Type `D_8024F4E0` as `Vec3` (`D_8024F4E0.x/.y/.z`)** (`4280 -> 1385`): mixing `D_8024F4E0.x` with separate `extern s32 D_8024F4E4`/`D_8024F4E8` prevented GCC from sharing the base register and struct copy layout.
5. **Hoist `s32 off = camTrack->unk24 - playerNode->y;` before interleaved `x`/`z`/`y` ease updates** (`1385 -> 160`): computing `dx`, storing `D_8024F4E0.x -= dx`, computing `dz`, storing `D_8024F4E0.z -= dz`, subtracting `off` from `pathPos.y`, computing `dy`, and storing `D_8024F4E0.y -= dy` gave the target's exact `$s2`/`$s0`/`$s1` allocation and load order (without `off` hoisted: `1390`; with `off` hoisted before `z`: `2230`; with `off` hoisted before `x`: `160`).
6. **Move `scale = 0x100;` before `if (camTrack != NULL)`** (`160 -> 0`): inside the `if`, `addiu $s4, $zero, 0x100` landed in the `beq $v1, 0x20` delay slot; before the `if`, it fills the `beqz $s0` delay slot. Automated as JSON rule `guard_const_local_before_if` (RetroReversing/decomp-repair#8197).

## Verification

- Matched in the running app via `setup.py try` (`case_id=296352744949`, `func_80219288: matched; 322 instructions; saved historical score 0`).
- `guard_const_local_before_if` tested with prebuilt `decomprepair`: `rules check` ok; `cand5.c` + target asm -> 1 child scoring `0`; `match.c`, global-first-inside-`if`, and `empty.s` -> 0 children.
