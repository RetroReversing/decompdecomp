---
title: kmc inlined flag guard and u16 postdec
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A 96-instruction N64 player idle update (`func_80233628_code_80232018_B42F8`, renamed `updatePlayerIdleMotion` in `tarzan`) compiled with `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`. Its m2c draft started at score 1060 with three mismatches:

1. An indirect call through a global function pointer drafted with a spurious self-argument (`M2C_UNK (*fn)(M2C_UNK); fn(fn);`) because GCC chose `$a0` for `jalr $a0`.
2. A global halfword counter drafted as `extern u16 g; ... g -= 1; if (g & 0x8000)` where the target does `lhu`, `addiu -1`, `sll 16`, `lui`, `bgez` (with `sh` in the delay slot).
3. An inlined boolean guard helper flattened into `var = 0; if (!(c1)) { if (c2) { t = rhs; ... var = 1; } else { var = 0; } } if ((var == 0) && ...)` where the target sets `v0 = 0` in the `bnez` delay slot, branches out on `!c2` to `move v0, zero`, and returns `1` via `j` with `addiu v0, 1` in the delay slot.

The source change, and the measured result before and after (scores, the judge used):

Measured serially with `fast_judge.py` and confirmed byte-identical in the app judge (`compile_and_diff`, revision `1aa529bcfe4add411418`):

- Saved best (m2c draft): `1060`
- Edit A alone (`extern void (*fn)(void); fn();`, existing rule `extern_indirect_self_call_void`): `735`
- Edit B alone (`extern s16 g; ... if (g-- < 0)`, new rule `extern_u16_postdec_sign_test`): `550`
- Edits A + B together (no inline helper): `225`
- Edits A + B + Edit C (`static inline s32 helper(void)` with `if (c1) return 0; if (c2) { ... return 1; } return 0;`, new rule `m2c_inlined_flag_guard_helper`): `0`

Both new JSON rules landed in `RetroReversing/decomp-repair#7995`. Chaining the prebuilt `decomprepair` binary from the saved best reproduces `1060 -> 735 -> 225 -> 0` automatically, with `0` children on the matched source.

Failed experiments that would otherwise be repeated:

- Writing the inlined helper as `if (c1 || !c2) return 0;` inverted the second branch polarity (`bnez $v0` with `j; move $v0, $zero` instead of `beqz $v0`): `320` instead of `0`.
- Dropping only the redundant `else { var_v0 = 0; }` without extracting the `static inline` helper stayed at `225`.

What is controlled evidence and what is one function:

Single-function observation on `tarzan` `updatePlayerIdleMotion` (`func_80233628_code_80232018_B42F8`). Isolated edit scores and the automated 3-rule chain were measured against the app's exact judge (`fast_judge.py`); final match verified by `compile_and_diff`.
