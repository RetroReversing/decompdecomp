---
title: KMC GCC 2.7.2 mixed-type callee prototype ending in s8 flips to u8 for addiu 0xF8
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-29
---

A 60-instruction N64 gameplay function (`tarzan`, `func_801E8A74`, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`, unchanged profile). The m2c draft started at score 320 with two real differences:

1. Missing 4th `u16` argument at offset `0x16` to `func_801609BC` (target loads `lhu $a3, 0x16($s1)`). Already handled by `decomp-repair`'s `loaded_call_argument`.
2. Target loads `addiu $a2, $zero, 0xF8` for `func_80025998(0, 3, -8)`. The callee's matched C declared `void func_80025998(s32, s32, s8);` even though it only reads `arg2` as an unsigned byte (`var_a3 & 0xFF`).

Measured ablation with `fast_judge.py`:
- m2c draft baseline: 320
- Edit 1 alone (4th arg to `func_801609BC`): 150
- Literal `-8` -> `0xF8` keeping `s8` prototype alone: 320 (with edit 1: 150)
- Edit 2 alone (`void func_80025998(s32, s32, u8);`, keeping `-8` or using `0xF8`): 170
- Edit 1 + edit 2 (keeping `-8` or using `0xF8`): 0 (byte-identical; confirmed via `setup.py try` and `get_function(section="summary")`).

Why `call_negative_byte_literal_unsigned` missed it:
Its companion sites only matched all-`s8` prototypes (`(s8)`, `(s8, s8)`, `(s8, s8, s8)`), so it rewrote `-8` -> `0xF8` while leaving `void func_80025998(s32, s32, s8);` unchanged. Under KMC GCC 2.7.2, `0xF8` is still sign-extended to `-8` under an `s8` prototype parameter.

Fix: RetroReversing/decomp-repair#7949 extends `rules/call_negative_byte_literal_unsigned.json` with a companion declaration site scoped by `@SAME:f@` that flips a trailing `s8` / `signed char` parameter to `u8` in mixed-type prototypes (no engine change needed; compatible with the pinned engine). Tested with the prebuilt `decomprepair` binary via `DECOMP_REPAIR_RULES` on a scratch copy/id:
- draft 320 -> 170
- after `loaded_call_argument` (150) -> 0
- existing `(s8, s8, s8)` case unchanged
- negative case (`addiu $a2, $zero, -2`): `[]` (no child).

What is controlled evidence and what is one function:
The ablation isolates both edits on `func_801E8A74` (one function, controlled with `fast_judge.py`); the `s8` -> `u8` prototype requirement under KMC GCC 2.7.2 is confirmed directly because changing only the literal from `-8` to `0xF8` leaves the score identical (320 or 150), while changing only the prototype parameter from `s8` to `u8` drops it to 170 alone and 0 with the 4th argument.
