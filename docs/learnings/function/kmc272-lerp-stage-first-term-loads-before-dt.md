---
title: Staging three leading loads before dt = arg0 - t0 resolves parameter conflict and regalloc swap (KMC GCC 2.7.2 -fno-schedule-insns)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -fno-schedule-insns
evidence: verified
date: 2026-12-29
---

In a 105-instruction integer linear-interpolation function (`tarzan` `func_800038A8`, auto-renamed `sampleTimedPathSegment`, `main`), the saved best scored 890 under default `-O2` (where `sched1` hoisted the halfword `w` loads ahead of `x`, `y`, `z`), 165 under `-fno-schedule-insns`, and 160 after moving `arg2[0] = x + arg1[0];` right after `x /= arg0;`.

With `w0` and `w` split (`w0 = ...; w = w0 / dt;`) and a separate `dt` local reused for `dx` (`m0.c`, 340 under `-fno-schedule-insns`), `local-alloc` placed `x`, `y`, `z`, `w0`, `w`, and `dt` in the exact target registers (`$a0`, `$a2`, `$v1`, `$a1`, `$a1`, `$t2`), leaving only two issues:
- `arg0` stayed in `$a0` instead of moving to `$v1` in the prologue (`move $v1, $a0`), because `arg0` died at `subu $t2, $a0, $t0` before `lw $a0, 0x1c($t1)` (`xhi`) ran. Without `$v1`, `sched2` also could not lift `lw $a0, 0x1c($t1)` above `subu`.
- `arg1[3]` (48 live insns) and `arg1[0]` (46 live insns) swapped `$a3` and `$t0` because `arg1[0]` was born slightly later and thus had a shorter live range in `local-alloc`.

Measured edit table under `gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2 -fno-schedule-insns`:
- `best.c` (default `-O2`: 890): 165
- `best.c` + move `arg2[0]` store after `x /=`: 160
- `best.c` + move `arg2[0]` + stage `(t0, xhi, x0)`: 165
- `best.c` + move `arg2[0]` + `dt` + stage `(t0, xhi, x0)` (no `w0` split): 175
- `best.c` + move `arg2[0]` + `w0` split (keep `arg0`): 205
- `best.c` + move `arg2[0]` + `w0` split + stage `(t0, xhi, x0)` (keep `arg0`): 195
- `m0.c` (`w0` split + `dt`, no staging): 340
- `m0.c` + `xhi = arg1[7];` before `dt`: 20 (`arg0` conflicts with `$a0` -> `$v1`, `sched2` lifts load; only `lw $a3, 0xc($t1)` / `lw $a0, 0x1c($t1)` order differs)
- `m0.c` + `t0 = arg1[3]; xhi = arg1[7];` before `dt`: 30 (`$a3`/`$t0` swapped)
- `m0.c` + `t0 = arg1[3]; xhi = arg1[7]; x0 = arg1[0];` before `dt` (reusing `t0` and `x0` later): **0 (byte-identical)**

Under default `-O2`, the same staged source scored 955; wrapping `w0` alone in `do { ... } while (0);` gave 235 and wrapping both `t0..z` and `w0` gave 190 (`$t1`/`$t2` swapped). Because 13 functions in the project already use `-fno-schedule-insns`, the clean non-scaffolded source was applied per-function via `suggest`.

Note: single-function verified result (not a controlled multi-function regression). Automated by `decomp-repair` rule `lerp_stage_first_term_loads_before_dt` (RetroReversing/decomp-repair#7999): verified on `m0.c` -> score 0 with `fast_judge.py`, negative controls (`exact.c`, `best.c`) emit `[]`.
