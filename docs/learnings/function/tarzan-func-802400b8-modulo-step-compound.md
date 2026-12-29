---
title: tarzan func_802400B8_code_80240008 modulo step compound and default-first switch
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: controlled
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

`tarzan` `func_802400B8_code_80240008` (unit `code_80240008`, 200 instructions, `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`, saved m2c draft score 17702). An overlay ambient sound dispatcher with VRAM-colliding globals (`&initEffectEmitter + 0xXX`, `&setEnemyHitboxStateAlt + 0xXX`, `&updatePlayerSidestep + 0xXX`, `&updateChaseAttackState + 0xXX`, and `*(s32 *)0x80246DC8`), a 4-case + default `switch` on `D_80246DC8`, and four modulo-wrap random picks of the form `(G + 1 + Rand_Range(N)) % M` where `Rand_Range` returns `u32`.

The source change, and the measured result before and after (scores, the judge used):

All scores measured with `fast_judge.py` (`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`), final match verified in app (`rev e8db069eec83093296f1`):
1. Starting saved m2c draft: **17702**.
2. Split VRAM-colliding globals into separate `extern s32 D_80246DC8`, `D_80246DBC`, `D_80246DA0..D_80246DD8`, and table externs `D_80245C64..D_80245CAC`, eliminating CSE of `*(s32 *)0x80246DC8` into `$s0` and the extra stack slot.
3. Replaced m2c's `if` ladder with `switch (D_80246DC8)` with `default:` written first (`mips_switch_default_arm_written_first` already covers this).
4. Rewrote `G = (G + 1 + Rand_Range(N)) % M;` into `G += (s32)Rand_Range(N) + 1; G %= M;` (keeping the real `u32 Rand_Range(u32);` prototype; **0** also without `(s32)` cast, and **0** with `G = (G + ((s32)Rand_Range(N) + 1)) % M;`).
5. Landed as pure JSON rule `modulo_step_add_compound` in `RetroReversing/decomp-repair#8201`:
   - `pos1` (`G = (G + 1 + (s32)Rand_Range(N)) % M`): 1 child, **3260 -> 0**
   - `pos2` (`idx = (G + 1 + (s32)Rand_Range(N)) % M; G = idx; playSfxAt(tbl[idx], ...)`): 1 child, **3440 -> 0**
   - `pos3` (`G = (G + 1 + Rand_Range(N)) % M`, no cast): 1 child, **7070 -> 0**
   - `neg1` (already compound `exact.c`): 0 children (score 0)
   - `neg2` (`pos1.c` with `addiu $v0, $v0, 0x1` in asm): 0 children (score 3260)

Failed experiments (ablations from `exact.c`):

- `default:` placed at end of `switch`: **10420** (vs **0** first).
- Single statement `G = (G + 1 + (s32)Rand_Range(N)) % M;`: **3260** (emits `addiu $v0, $v0, 1; addu $v1, $v1, $v0` instead of `addiu $a3, $a3, 1; addu $a3, $a3, $v0`).
- Temp local `idx = (G + 1 + (s32)Rand_Range(N)) % M; G = idx;`: **3440**.
- Temp local `idx = (G + ((s32)Rand_Range(N) + 1)) % M; G = idx;`: **2640**.
- Temp compound `idx = G; idx += (s32)Rand_Range(N) + 1; idx %= M; G = idx;`: **4522**.
- Reverting only `default:` arm back to `G = (G + 1 + (s32)Rand_Range(N)) % M;`: **2615**.

What is controlled evidence and what is one function:

Controlled single-edit ablations from `exact.c` on one function (`tarzan` `func_802400B8_code_80240008`). Hypothesis (unverified in GCC 2.7.2 source): right-grouped `G + (f(A) + K)` and compound `G += f(A) + K; G %= M;` avoid the left-associative operand swap that puts `addiu` on `$v0`, and `G += ...; G %= M;` narrows a `u32` call result to `G`'s signed `s32` type before `%`.
