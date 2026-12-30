---
title: "KMC 2.7.2: scalar RMW as array[0] and offset bitfield view over base symbol"
kind: function
compiler: "gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2"
evidence: verified
date: 2026-12-30
---

# KMC 2.7.2: scalar RMW as array[0] and offset bitfield view over base symbol

Tarzan `func_80165BF0_code_80165BF0` (unit `code_80165BF0`, 105 insns): `3059 -> 0` (byte-identical).

## Progression

- Saved best (m2c draft with `MULTU_HI`, 3-arg `s8` callee, `M2C_FIELD` masks): `3059`
- Clean typed bitfields + `score %= 100` + 0-arg `s32` callee: `2590`
- Byte-aligned `HudRow` (`u8 unk[4]` instead of `u32 unk` so GCC emits `lbu` not `lw`): `1130`
- `extern u32 score[]; score[0] %= 100;` alone (from `1130`): `505`
  - GCC emits `lui $a1, %hi(score); addiu $a1, $a1, %lo(score); lw $a0, ($a1); ... sw $a0, ($a1)` instead of separate `%hi`/`%lo` load and store pairs, and schedules `addiu $sp, -0x18; sw $ra, 0x10($sp)` above the divide.
- `((BonusTableView *)D_800DD258)->flags.bits |= 1 << (timeBonusTier + 3);` alone (from `1130`): `625`
  - Accessing the 32-bit bitfield at offset `+0x18` past `D_800DD258` (`0x800DD270` = `D_800DD259 + 0x17`) instead of `extern BonusFlagsWord D_800DD270;` keeps `%hi`/`%lo` `lw`/`sw` addressing (no hoisted `addiu $a2`) and schedules `srl $a0, $a0, 1` before `addiu $v1, $v1, 3`.
- Plain `extern u32 D_800DD270;` mask/shift expression with `score[0] %= 100;`: `60` (2 reordered instructions).
- Both together: `0` (exact match).

## Failed / negative checks

- `-fno-schedule-insns` on `cand2.c`: `1595` (worse than default `1130`).
- `volatile u32 score`: `1130` (unchanged).
- `volatile BonusFlagsWord D_800DD270`: `1565` (worse).

## Repair

Merged JSON rule `scalar_extern_rmw_array_zero` in `RetroReversing/decomp-repair#8526` (`625 -> 0` on `cand_before_rule.c`, `1130 -> 505` on `cand2.c`; no cargo build required).
