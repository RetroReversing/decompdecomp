---
title: "KMC GCC 2.7.2: s16 for-step biv width, masked halfword assign-in-compare, and indirect-call fence"
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

# KMC GCC 2.7.2: s16 for-step biv width, masked halfword assign-in-compare, and indirect-call fence

- Kind: function
- Compiler: `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`
- Evidence: single-function verified match (`tarzan`, `func_80216A20`, 227 instructions, `1370 -> 0`; earlier history `22700 -> 3395 -> 1370`).
- Rules: `kmc_masked_cmp_assign_in_condition`, `kmc_s16_for_step_widen_s32` (RetroReversing/decomp-repair#8010).

## Symptoms and measured edits

Starting from the saved best (`1370`, 14 differing rows, frame `-0x38` and `$s0..$s5` exact):

1. **`addiu $s1, $s1, -0x180` associated onto `y` or the second `Rand_Range` (`1370 -> 1160 -> 1010`).**
   - Before: `y - (temp_s1_2 - 0x180) + Rand_Range(0x200)` folded `+ 0x180` onto `y` (`addiu $a1, $a1, 0x180`).
   - Intermediate: `y - temp_s1_2 + 0x180 + Rand_Range(0x200)` folded `+ 0x180` onto the second `Rand_Range` return (`addiu $v0, $v0, 0x180`, score `1160`).
   - After: `s32 r4 = Rand_Range(0x200); s32 t = temp_s1_2 - 0x180; ... y - t + r4` kept `addiu $s1, $s1, -0x180` on `$s1` in the exact target slot (`1010`).

2. **`beqz $s1, 0x304` instead of `beql $s1, $zero, 0x30c; addiu $s4, $s4, 1` (`1010 -> 710`).**
   - Before: `s16 var_s2;` stepped by `var_s2 += 0x200` in the `for` header.
   - After: `s32 var_s2;`.
   - From `cc1 -da`: widening `var_s2` lets `loop.c` verify `reg 73` as a second biv alongside `reg 81` (`var_s4`), which flips `reorg`'s branch delay-slot fill of the null guard to `beql` with `addiu $s4, $s4, 1` in the slot and fixes the loop backedge displacement (`1440ffb7`).
   - Failed alternatives: `u16 var_s2`, `s16`/`u16`/`u32 var_s4`, `var_s4 != 8`, `continue` splits, and `do`/`while` rewrites did not flip `beqz` to `beql`.

3. **Missing `andi $v0, $v1, 0xffff` after `lhu` on a `u16` global (`1010 -> 910` alone, `710 -> 610` with edit 2).**
   - Before: `mode = 3; if ((G & 0xFFFF) != mode)` let `combine` drop `zero_extendhisi2` (`subreg:SI (reg:HI)`).
   - After: `if (G != (mode = 3))` preserved `zero_extendhisi2` (`andi $v0, $v1, 0xffff`).

4. **Indirect call argument `mode` assigned `$a1` instead of `$a0`, with `sh $a1` before `jalr` instead of `sh $a0` in the delay slot (`610 -> 300`).**
   - From `cc1 -da`: `cse` replaced `mode` with `const_int 3` at the call argument setup, and `sched` hoisted `set $a0, 3` above `sh` of `mode`, creating a conflict with `$a0` (`pseudo 96 is live with hard regs 2 4 29`).
   - After (scaffolding): `s32 (*fn)(s32); do { fn = D_8024EB38; D_801922C0 = D_801921BC; D_801921BC = mode; } while (0); fn(mode);`. This keeps `mode` in `$a0`, schedules `lw` of the function pointer before the stores, and places `sh $a0` in `jalr`'s delay slot.
   - Failed alternatives: wrapping only `D_8024EB38(mode)` in `do { } while (0)` scored `700`; wrapping only the stores without loading `fn` inside scored `700` (loaded `fn` after the stores); `fn = D_8024EB38;` without `do { } while (0)` stayed `610`.

5. **Two `j` targets landing at epilogue `+0x368` instead of `+0x350` (`300 -> 0`).**
   - Previous notes mistook the `+0x350` jump target for an overlay/tail-call mismatch. At 227/227 exact instructions, `+0x350` was simply the fallthrough `if (func_8000E880(arg0) != 0) { func_8000AD60(arg0); }` block. Removing the `return;` at the end of `case 0` and the `default: return;` arm closed `300 -> 0`.
