---
title: The first scheduler pins a flag's cut to its branch unless loop notes hold it (GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Case: `k = 0.0f; if (flag & 0xFF) { k = G; }` at the top of a function. The target has `andi $a0; sw $ra; sdc1 $f20; mtc1 $zero, $f20; nop;
beqz $a0`; every plain spelling gives `sdc1; mtc1; andi; beqz` with `sw $ra` in the slot (280, eight blocks after it exact).

sched.c schedules a block backwards. `adjust_priority` gives an insn the branch's own priority when `birthing_insn_p` says it sets a
live register that is set once (`reg_n_sets == 1`). The `andi`'s pseudo is, `k` is set twice, so the `andi` is always taken first, next to
the branch, and the source order of the two never matters. Read in the `.sched` dump: `ready list at T-2: 19 (1) 16 (7f000001)`.

Same 280, all of them: the cut in an `s32`, `u32` or `u8` local before or after the default, `arg0 &= 0xFF`, a `u8`, `s32` or
K&R parameter, `if`/`else`, a ternary assigned to `k`, a helper returning the limit, a `goto` round the override.

What moves it is a loop's notes: `f = flag & 0xFF; do { k = 0.0f; if (f) { k = G; } } while (0);` or the `do` round the default alone, 0.
Round the cut 60, round the whole statement with the cut inside its test 160, round more of the function 195 and up.

One function; the scheduler's part is from its source and dumps. A macro body is the likely source of such a `do`, which is a guess.
