---
title: KMC global state transition rule must match M2C_FIELD hooks and dec/hex immediates
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

In `tarzan` `func_80232C8C_code_80232018_BF808` (37 instructions, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`), the target implements an inlined global state transition helper (`set_mode(s8 mode)`) that loads mode `0x8` into `$a0` (`addiu $a0, $zero, 0x8`), compares the current halfword global against `$a0`, saves the previous value, and executes `jalr` with `sh $a0, %lo(cur)($at)` in the delay slot. It is the exact twin of `func_8023342C_code_80232018_B42F8` (mode `0x30`, `decomp-repair#7973`).

The saved m2c draft (score `545`) differed from the twin in two ways that caused JSON rule `global_transition_const_local_void_hook` (`decomp-repair#7973`) to emit `[]`:

1. **Indirect callee syntax:** m2c drafted the hook as `M2C_FIELD(&sym, M2C_UNK (**)(M2C_UNK), 0x24)(8);` instead of `fn(8);`.
2. **Decimal C vs hexadecimal assembly:** m2c emitted decimal `8` in C while the `.s` listing emitted `addiu $a0, $zero, 0x8`, so `asm_matches` checking only `{val}` failed even when `fn` was rewritten to an identifier.

Measured isolated edits (`fast_judge.py`, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`):

- Saved best (m2c draft): `545`
- Drop hallucinated call argument alone (`((void (*)(void))M2C_FIELD(...))();`): `250`
- Bind mode constant to `s32` local before `prev = cur; cur = _mode;` alone: `40`
- Both combined (either rule-emitted `M2C_FIELD` form or clean `static inline void set_mode(s8 mode)` with `D_802384D4()`): **`0`** (`byte-identical`, confirmed live via `compile_and_diff`)

Extending `rules/global_transition_const_local_void_hook.json` (`RetroReversing/decomp-repair#7975`, schema 1, no Rust / no build) to accept `M2C_FIELD(..., off)` callees and check `(?:0x{=val:X}|{val})\b` in `asm_matches` makes the rule emit the exact `0`-score child on `func_80232C8C_code_80232018_BF808` while still matching `func_8023342C_code_80232018_B42F8` (`0x30`) and rejecting mismatched call arguments, mismatched assembly immediates, and `jalr; nop`.

Evidence scope: verified on the two `tarzan` twins (`func_8023342C_code_80232018_B42F8` mode `0x30` and `func_80232C8C_code_80232018_BF808` mode `8`/`0x8`), plus negative checks for wrong argument, wrong immediate, and `jalr; nop`.
