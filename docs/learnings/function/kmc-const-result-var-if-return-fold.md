---
title: KMC GCC 2.7.2 constant result local around guarded return
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

`tarzan` `func_80232BD4_code_80232018_BF808` (46 instructions, `code_80232018_BF808`), compiled with `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`.
Its m2c draft (saved score 975) had two hallucinated self-arguments on `M2C_FIELD(&updatePlayerTagReturn, M2C_UNK (**)(M2C_UNK), off)(M2C_FIELD(...))` (from `lw $a0, ...; jalr $a0`) plus a redundant constant result local around a guarded return:

```c
var_v0 = 1;
if (playerInvulnTimer == 0) {
    playerInvulnTimer = 0x3C;
    playerFlashTimer = 0x3C;
    return 1;
}
return var_v0;
```

m2c emits this because GCC fills the `bnez $v0, epilogue` delay slot with `addiu $v0, $zero, 1` and emits `j epilogue; addiu $v0, $zero, 1` at the end of the `if` body.

The source change, and the measured result before and after (scores, the judge used):

Measured with `fast_judge.py` (`decomp judge-worker`, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`):

- m2c draft baseline: `975`
- Drop self-arg on site 1 only: `510`
- Drop self-arg on site 2 only: `500`
- Drop self-args on both sites (`m2c_field_indirect_self_call_void`): `315`
- Fold `var_v0 = 1; if (C) { BODY return 1; } return var_v0;` into `if (C) { BODY } return 1;` (`m2c_const_result_var_if_return_fold`, `RetroReversing/decomp-repair#7993`): `660` alone
- Both combined: **`0` (byte-identical)**
- Submitted clean C (`updatePlayerTagReturn[0x24 / 4]()`, `prevPlayerMode = playerMode;`): **`0` (byte-identical)**, confirmed by the app (`case_id=296352744788`).

Keeping the inner `return 1;` caused GCC to place `j epilogue` before the final store (`sh $v1, %lo(playerFlashTimer)($at)`) and load `0x3C` into `$v1` instead of `$v0`.

Failed experiments that would otherwise be repeated:

- `prove_chain.py` alone on the draft stopped at `210` (`m2c_field_indirect_self_call_void+repeated_error_return_end_label`).
- Inlining `temp_v0`/`temp_v1` into `prevPlayerMode = playerMode;` alone or with either edit had no score effect (`975 -> 975`, `315 -> 315`, `660 -> 660`).

What is controlled evidence and what is one function:

This is one function (`tarzan` `func_80232BD4_code_80232018_BF808`) with a controlled 2x2x2 ablation across the three edits above. No Rust/engine change was needed; automated as JSON rule `rules/m2c_const_result_var_if_return_fold.json` in `RetroReversing/decomp-repair#7993`.
