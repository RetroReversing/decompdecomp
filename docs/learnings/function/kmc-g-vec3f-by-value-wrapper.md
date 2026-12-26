---
title: KMC GCC 2.7.2 -O2 -g: by-value Vec3f forwarding wrapper and unfilled jr ra delay slot
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: controlled
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags:

A 14-instruction N64 forwarding wrapper (`rainbow-six/func_8002E014`) saved at score **175** under `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`, with a closer profile probe of **15** under `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -g` (matching 7 of 8 deciding nearest neighbours). The saved best used a wrong `*(volatile s32 *)&arg1..3` workaround and omitted `arg0`, calling the matched callee `func_800195EC` with 3 arguments even though its exact-matched signature is `void func_800195EC(void *arg0, f32 arg1, f32 arg2, f32 arg3)`.

The target assembly stores and immediately reloads `$a1`, `$a2`, `$a3` through three consecutive stack home slots (`sw $a1, 0x1C($sp); lw $a1, 0x1C($sp); sw $a2, 0x20($sp); lw $a2, 0x20($sp); sw $a3, 0x24($sp); lw $a3, 0x24($sp)`), calls `func_800195EC`, restores `$ra`, releases the frame, and ends `jr $ra; nop`. All 6 callers fill three consecutive stack words before loading `$a1`–`$a3`.

The source change, and the measured result before and after (scores, the judge used):

All scores measured with `fast_judge.py` and confirmed via `compiler_experiments` + `suggest`:

- Saved best (3-arg `volatile` workaround, dropped `arg0`) under `-O2` (no `-g`): **175**; under `-O2 -g`: **15** (note: autopilot also probed `sn-n64-272-0006 -O2` at **15** because it interpreted the unfilled `jr $ra; nop` slot as SN GCC 2.7.2 rather than KMC `-O2 -g`).
- Faithful 4-arg scalar signature (`void f(void *arg0, f32 arg1, f32 arg2, f32 arg3)`) forwarding to `func_800195EC(arg0, arg1, arg2, arg3)`: **760** under `-O2`, **600** under `-O2 -g` (missing all 3 `sw`/`lw` home-slot pairs).
- Faithful 4-arg with by-value `typedef struct { f32 x, y, z; } Vec3f; void f(void *arg0, Vec3f v) { func_800195EC(arg0, v.x, v.y, v.z); }`: **160** under `-O2` (only `addiu $sp, $sp, 0x18` moved into `jr $ra`'s slot), **0** under `-O2 -g` (`EXACT`, `trial_id=536b08b280e71d4f8b1f`, applied via `suggest`).

Failed experiments that would otherwise be repeated:

- Forwarding `Vec3f` by value directly to a `Vec3f`-typed callee prototype (`func_800195EC(arg0, v)`): **1050** under `-O2`, **490** under `-O2 -g` (`struct { s32 x, y, z; }` scored the same).
- Copying `Vec3f t = v;` to a local before forwarding: **1313** under `-O2`, **1044** under `-O2 -g`.
- Unmatched `volatile` casts on scalar arguments (`*(volatile s32 *)&arg1..3`) match at **0** under `-O2 -g` with 4 arguments too, so they can mask the true by-value `Vec3f` signature — prefer the faithful struct parameter.

Automated repair: JSON rule `vec3f_by_value_wrapper` merged in `RetroReversing/decomp-repair` PR #6992.

What is controlled evidence and what is one function:

Controlled on `rainbow-six/func_8002E014`: holding the scalar 4-arg body fixed and changing only the parameter/call unpacking to by-value `Vec3f` moved **600 → 0** under `-O2 -g` (**760 → 160** without `-g`); toggling only `-g` on the faithful `Vec3f` source moved **160 → 0**. Single function (`func_8002E014`).
