---
title: kmc split irregular four case switch and self arg
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: observation
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

Tarzan `func_801A03E8` (`code_80232018_B42F8`, 52 instructions, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`). Previously trimmed from 2036 bytes to its true 52-instruction extent (next prologue at `0x801A04B8`). The saved autopilot m2c draft (score 1535) split a 4-case `switch (arg0)` (cases 1..4 returning `1`, default returning `0`) into `if (arg0 != 2) { if (arg0 < 3) { if (arg0 != 1) return 0; goto block_9; } switch (arg0) { /* irregular */ case 3: ... goto block_8; case 4: ... D_8023C8F0(D_8023C8F0); return 1; default: return 0; } } else { ... block_8: if (var_v0 != 0) { block_9: func_80237554_code_80232018_B42F8(); return 1; } return 1; }`. It also passed a hallucinated self-argument `D_8023C8F0(D_8023C8F0)` to the indirect `void (*D_8023C8F0)(void)` call (target loads `D_8023C8F0` into `$a0` and executes `jalr $a0` with `sh $v0, %lo(prevPlayerMode)($at)` in the delay slot).

The source change, and the measured result before and after (scores, the judge used):

Measured with `fast_judge.py` (`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`):
- Saved m2c draft (`best.c`): `1535`
- Drop bogus self-arg alone (`D_8023C8F0(D_8023C8F0)` -> `D_8023C8F0()`, existing `rule:extern_indirect_self_call_void`): `1535 -> 920`
- Restore clean 4-case `switch` alone (new `rule:m2c_four_case_split_irregular_goto_switch`, RetroReversing/decomp-repair#8109): `1535 -> 335`
- Both rules composed (`m2c_four_case_split_irregular_goto_switch` then `extern_indirect_self_call_void`): `1535 -> 335 -> 0` (byte-identical)
- Confirmed in the running app: `func_801A03E8` matched (`0`, 52 instructions).

Note on variants that all scored `0` once both changes were applied:
- Case order `1, 2, 3, 4` vs `2, 1, 3, 4`
- `(u32)(playerSpeedScale + 8) < 0x11U` vs `playerSpeedScale >= -8 && playerSpeedScale <= 8`
- Function-level `u16 temp_v0;` vs block-local `u16 temp_v0 = playerMode;`

Failed experiments that would otherwise be repeated:

- Expanding `goto block_8`/`goto block_9` while keeping m2c's outer `if (arg0 != 2) { if (arg0 < 3) ... switch (arg0) ... } else ...` structure stayed at `920` (with self-arg dropped), with or without block-local `temp_v0`.
- Remember that in `decomp-repair` JSON rules, `@INTEGER@` expands to integer *type names* (`s8|u8|s16|...`), not numeric literals; numeric literals must use `(?:0[xX][0-9A-Fa-f]+|\d+)`.

What is controlled evidence and what is one function:

Controlled on `func_801A03E8`: each edit was ablated separately and together with `fast_judge.py`, and both JSON rules were verified with the prebuilt `decomprepair` binary (positive case emits 1 child matching the measured scores; already-clean `switch` emits 0 children). Single function observation for the split-irregular-switch rule (`RetroReversing/decomp-repair#8109`).
