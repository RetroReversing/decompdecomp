---
title: KMC GCC 2.7.2 -O2 -g: plain C without fences and two-line shift-add multiply for * 0xC
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: controlled
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 26-instruction N64 ring-buffer append function (`rainbow-six/func_8000D9E8`) saved at score **60** under `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2` using two nested `do { ... } while (0);` fences around the body. The brief's compiler check noted that 12 of 12 nearest matched neighbours used `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g` instead.

The target assembly computes `idx * 12` as `sll $v1, $v0, 1; addu $v1, $v1, $v0; sll $v1, $v1, 2`, then increments and stores `idx`, runs `slti $v0, $v0, 0x10`, performs three word stores at offset `+0x3110`/`+0x3114`/`+0x3118`, and ends with `bnez $v0, .L; nop; sw $zero, ...; jr $ra; nop`.

The source change, and the measured result before and after (scores, the judge used):

All scores measured with `fast_judge.py` and confirmed via `compiler_experiments` + `suggest` in the running app:

- Saved fenced best under `-O2` (no `-g`): **60** (`slti $v0, $v0, 0x10` moved after the three stores).
- Saved fenced best under `-O2 -g`: **60** (same diff).
- Plain C (both `do-while` fences removed, `temp_v1 = temp_v0 * 0xC;`) under `-O2` (no `-g`): **360** (`reorg` filled `bnez`'s delay slot with the third word store; `addiu $v0, $v0, 1` hoisted before `sll $v1, $v1, 2`).
- Plain C under `-O2 -g`: **60** (`bnez $v0, 0x60; nop` and `slti` placement both exact; only `addiu $v0, $v0, 1` vs `sll $v1, $v1, 2` swapped).
- Plain C with two-step shift multiply (`temp_v1 = (temp_v0 << 1) + temp_v0; temp_v1 = temp_v1 << 2;`) under `-O2` (no `-g`): **300**.
- Plain C with two-step shift multiply under `-O2 -g`: **0** (EXACT match; matched via `compiler_experiments` trial `e2bd371ddae31bd16689` and `suggest`).
- Also exact (0) under `-O2 -g`: keeping a `do { ... } while (0);` fence around only the multiply (`temp_v1 = temp_v0 * 0xC;`), which confirms the fence was standing in for the two-line statement boundary.

Hypothesis (not confirmed in compiler source): under `-O2 -g`, line-number notes prevent `dbr`/`reorg` from pulling the third word store into the `bnez` delay slot, and splitting `d = x * 0xC;` onto two lines prevents scheduling from moving the subsequent `addiu` between `addu` and the final `sll 2`.

Failed experiments that would otherwise be repeated:

- Single-line `((x << 1) + x) << 2;` under `-O2 -g`: **60** (no improvement over `* 0xC`).
- `s32 t = x * 3; d = t * 4;` under `-O2 -g`: **60**.
- `d = (x << 1) + x; d = d << 2;` without `-g`: **300**.
- `temp_flag = temp_v0 < 0x10;` (or `!(temp_v0 >= 0x10)`) under `-O2` (no `-g`): **360** (`beqz`/`xori` shape).
- Struct array cast / `s32` array pointer under `-O2 -g`: **1950** / **2445**.
- `idx++` post-increment under `-O2 -g`: **2330**.
- Compiler flags without `-g` (`-fno-schedule-insns`: **355**, `-fno-schedule-insns2`: **120**, `-fno-delayed-branch`: **360**, `-mips2`: **360**).
- `-g3` matched `-g` (**60** on the single-line `* 0xC` plain C).

Automated repair: JSON rule `kmc_g_mul12_two_step_shifts` merged in `RetroReversing/decomp-repair` PR #6989.

What is controlled evidence and what is one function:

Controlled on `rainbow-six/func_8000D9E8`: holding the source fixed and toggling only `-g` moved plain C from **360 → 60** (`* 0xC`) and **300 → 0** (two-line shift-add); holding `-O2 -g` fixed and toggling only `* 0xC;` vs the two-line shift-add moved **60 → 0**. Single function (`func_8000D9E8`).
