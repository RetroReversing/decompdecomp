---
title: Indirect self-call rules miss .L/renamed symbols in asm_matches
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-29
families: [extern_indirect_self_call_void, m2c_global_fn_ptr_own_address_arg_dropped]
---

## Symptom

On Tarzan `func_80232608_code_80232018_BF808` (41 insns, `code_80232018_BF808`), m2c drafted an indirect call through a global function pointer with a bogus self-argument:

```c
extern M2C_UNK (*func_8023851C_code_80232018_B42F8)(M2C_UNK);
...
func_8023851C_code_80232018_B42F8(func_8023851C_code_80232018_B42F8);
```

`prove_chain.py --families all --children 40` stalled at `130` (`335 -> 265 call_pointer_dead_temp -> 130 local_web_split`, cap 400). Dropping the self-argument and changing the declaration to `(void)` / `()` was immediately `335 -> 0` (byte-identical).

## Why the existing rules did not fire

In the target assembly listing, the symbol is a splat local label `.L8023851C_code_80232018_B42F8`, not `func_8023851C_code_80232018_B42F8`:

```asm
lui        $a0, %hi(.L8023851C_code_80232018_B42F8)
lw         $a0, %lo(.L8023851C_code_80232018_B42F8)($a0)
addiu      $v1, $zero, 0x11
lui        $at, %hi(D_801921BC)
sh         $v1, %lo(D_801921BC)($at)
lui        $at, %hi(D_801922C0)
jalr       $a0
sh         $v0, %lo(D_801922C0)($at)
```

Both `extern_indirect_self_call_void` and `m2c_global_fn_ptr_own_address_arg_dropped` required the C identifier (`{fn}` / `{f}`) literally inside `asm_matches`, so both returned `[]` on the real listing and produced the exact `335 -> 0` child when `.L8023851C_code_80232018_B42F8` was replaced with `func_8023851C_code_80232018_B42F8` in a scratch copy.

## Fix

Relaxed `asm_matches` in both rules (RetroReversing/decomp-repair#7954) to match any `%hi`/`%lo` symbol loaded into `$a0` (with a backreference in `extern_indirect_self_call_void`, and no intervening call or `$a0` clobber including the delay slot in both).

- Controlled check with `decomprepair run` (no cargo build) via scratch IDs:
  - `best.c` + real `.s` (`.L8023851C_code_80232018_B42F8`): 1 child each, both judged `0` (byte-identical) by `fast_judge.py`.
  - Fixed C (no self-arg) + real `.s`: `[]`.
  - `$a0` overwritten before `jalr $a0`: `[]`.
  - `$a0` overwritten in `jalr $a0` delay slot: `[]`.
  - `jalr $t9`: `[]`.

One function verified (`func_80232608_code_80232018_BF808`, `335 -> 0`).
