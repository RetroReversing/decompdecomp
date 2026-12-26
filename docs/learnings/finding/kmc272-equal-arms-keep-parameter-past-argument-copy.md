---
title: One lw based on the argument copy ($a1) where the target reads the saved register: a test with equal arms keeps the parameter alive (KMC GCC 2.7.2)
kind: finding
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

An 86-instruction N64 collision test (`gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2`, the function's own profile). Two arms each make the
same call `f(p->m, p, ..)`. The first loads `lw $a0, 0xAC($a1)`, the second `lw $a0, 0xAC($s0)`; plain C gives `$a1` in both.

The rule: local-alloc.c `optimize_reg_copy_1` looks forward from `$a1 = p` and, when p dies before the block ends, rewrites its uses
to `$a1`. In the second arm p must still be live after the call. No later instruction uses it, so the use was one the final
jump pass removed: the arm's last statement in both arms of a test, `if (p->x != 0) { S } else { S }` (or `p != 0`), with
S = `if (g(..) != 0) { return 1; }`. The matched sibling of this function tests a member there and passes different arguments in its
two arms, which is the likely origin (hypothesis).

Isolated judge: 205 -> 5 by writing m2c's status local as `return 1;` / `return 0;` (decomp-repair
`m2c_status_local_set_and_cleared_return_one`), 5 -> 0 with the equal arms in the second arm (`call_result_return_identical_guard`).
The app's judge says byte-identical.

Failed: the guard in the first arm 820, in both 815; a guard that returns after the call (`if (p == 0) return 0;`) 860; inside the
hit arm 644; a second pointer local, casts, the member read through another pointer, nested `if`s, `do { } while (0)` round the call: all
still 5; the member in a local 495.

The pass was read in the community reconstruction of the compiler's source and seen between the `.sched` and `.lreg` dumps. One function.
