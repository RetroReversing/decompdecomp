---
title: KMC GCC 2.7.2 credits screen: -fno-expensive-optimizations, s32 y accumulator, and block-local repeated string symbol
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -fno-expensive-optimizations
kind: function
date: 2026-12-30
evidence: verified
---

## Function

`tarzan` `func_8015CC50_code_8015CC50` (`code_8015CC50`, 1507 instructions; the last unclaimed non-wall function in the project, moving it from 2727/2832 to 2728/2832 matched).

## Symptom

- Under the project's default `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`, the compiler folds `y = 0; ... y += 0x10;` across the switch jump tables into `addiu $s1, $zero, 0x10` (m2c draft: `155860`, clean C: `138433`–`141938`).
- Target keeps `addiu $s1, $s1, 0x10` and `sll $a1, $s1, 16; sra $a1, $a1, 16` at every `drawTextString` call, plus `move $s2, $zero` / `move $s1, $zero` in the prologue.
- In cases 17 and 19, where a string symbol (`D_80169A18`, `D_80169B18`) is passed twice, the target hoists the symbol address into `$s0` (`lui $s0; addiu $s0; addu $a2, $s0, $zero`).

## Verified edit chain

| Step | Profile | Score |
|---|---|---:|
| Raw m2c draft (137 `s16 temp_s1_N = temp_s1_M + K;` locals) | `-O2` | 155860 |
| Raw m2c draft | `-O2 -fno-expensive-optimizations` | 101951 (app probe) |
| Clean `s16 y = 0; y += K;` | `-O2` | 151358 |
| Clean `s16 y = 0; y += K;` | `-O2 -fno-expensive-optimizations` | 36250 |
| Clean `s32 y = 0; y += K;` | `-O2` | 141938 |
| Clean `s32 y = 0; y += K;` | `-O1` | 17405 |
| Clean `s32 y = 0; y += K;` | `-O1 -fschedule-insns` | 1370 |
| Clean `s32 y = 0; y += K;` | `-O1 -fschedule-insns -fschedule-insns2` | 820 |
| Clean `s32 y = 0; y += K;` | `-O2 -fno-expensive-optimizations` | 850 |
| Swap prologue initialisers: `s32 ret = 0; s32 y = 0;` | `-O2 -fno-expensive-optimizations` | 820 |
| Function-level `const char *s;` assigned inline before first use in cases 17 and 19 | `-O2 -fno-expensive-optimizations` | 240 |
| Block-local `const char *s = D_80169A18/B18;` inside `{ ... }` for cases 17 and 19 | `-O2 -fno-expensive-optimizations` | **0** |
| Same source | `-O1 -fschedule-insns -fschedule-insns2` | **0** |
| Same source | `-O2` | 138433 |

## Repair rule

- `RetroReversing/decomp-repair` PR #8599: `rules/case_repeated_symbol_block_local.json`.
  - Wraps unbraced `case` arms that pass the same `extern` `char`/`u8`/`s8` array symbol twice with a character-pointer cast (when the target loads it into `$sN`) into `{ const char *__s_<sym> = <sym>; ... }`.
  - Verified with prebuilt `decomprepair`: `820 -> 410` (each arm) `-> 0` (both arms together); `[]` on negative control.

## Failed / negative experiments

- Plain `-O2` with `s32 y = 0;` and `const char *s = ...;` remained at `138433`.
- Passing the repeated strings as `(&sym) + offset` inside a block local scored `3520` (GCC folded sibling symbol offsets relative to `$s0`).
- Passing identical string literals directly without a block-local pointer stayed at `820`.
- Passing `extern const char D_80169A18[];` directly without a block-local pointer stayed at `820`.
- `-fforce-addr` (`2085`) and `-fno-schedule-insns` (`16355`) were worse; `-fcaller-saves` was unchanged (`820`).
- Hypothesis (not confirmed in GCC 2.7.2 source): `-fexpensive-optimizations` causes GCC 2.7.2 to constant-fold the `y = 0; y += K;` chain across the switch jump tables.
