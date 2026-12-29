---
title: KMC GCC 2.7.2 -O2 stale global fn-ptr args and unmasked compare assignment
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

Tarzan `func_8019AED4` (`code_80232018_B42F8`, 132 instructions, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`).
124/132 instructions matched; the remaining 8 rows (6 regalloc, 1 extra, 1 different) were solely in the
`playerMode != 0xD` block. The target loaded `playerMode` into `$a0`, `0xD` into `$a1`, emitted
`andi $v0, $a0, 0xFFFF` before `beq $v0, $a1`, and placed `sh $a1, %lo(playerMode)($at)` in the
`jalr $v0` delay slot. The saved 330 candidate allocated `mode` in `$a1`, `0xD` in `$a2`, `zext(mode)`
in `$a0` (feeding a hallucinated first argument to `D_8023C8C0`), and emitted an extra `addiu $a1, $zero, 0xd`.

Matched twins (`updatePlayerStateTick`, `updatePlayerControlFrame`) and neighbour (`updatePlayerAnchorInput`)
showed two facts:
1. The mode-change callback pointer takes no arguments (`void (*fn)(void)`).
2. The target constant is assigned inside the `if` condition: `if (prevMode != (newMode = 0xD))` with `s32 newMode`.

The source change, and the measured result before and after (scores, the judge used):

Measured with `fast_judge.py` (`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`) and confirmed byte-identical (0)
by `compile_and_diff` (`setup.py try`):
- Saved best (`void (*D_8023C8C0)(u16, u16)` + `s32 target = 0xD; if (mode != target)`): **330**
- Inline assignment only (keeping `(u16, u16)`): **330**
- Drop callback args only (`void (*D_8023C8C0)(void)` + `s32 target = 0xD; if (mode != target)`): **105**
- Drop callback args + literal `0xD` (no local): **235**
- Drop callback args + `u16 target; if (mode != (target = 0xD))`: **215**
- Drop callback args + `s32 target; if (mode != (target = 0xD))`: **0** (byte-identical)

Both `m = K; if (g != m)` (site 2) and `T m = K; if (g != m)` (site 3) were added to
`rules/kmc_masked_cmp_assign_in_condition.json` in `RetroReversing/decomp-repair` PR #8125; the emitted
rule children from both `105` forms judged **0**. Dropping hallucinated non-self args on indirect global
function-pointer calls (`330 -> 105`) is queued in `repair_queue.py` (`1798554456-a5ad`).

Failed experiments that would otherwise be repeated:

- `extern volatile u16 playerMode` (previous session, unsubmitted): reached 135 with `sh` in the delay slot,
  but was unfaithful; the target's `andi $v0, $a0, 0xFFFF` comes from `if (prevMode != (newMode = 0xD))`,
  not `volatile`.
- Changing only `target = 0xD; if (mode != target)` to `if (mode != (target = 0xD))` while keeping
  `(u16, u16)` stayed at 330.
- Using `u16 target` instead of `s32 target` scored 215.
- Comparing directly against literal `0xD` with no local scored 235.

What is controlled evidence and what is one function:

The ablation table above and the `kmc_masked_cmp_assign_in_condition` rule-child checks (`105 -> 0` for
both assignment and initialized-declaration forms, `[]` for the old rule and negative controls) are
controlled measurements on `func_8019AED4`.
