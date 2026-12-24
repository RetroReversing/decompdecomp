---
title: The branch tests the loaded register while the shift reads its copy, and a mask's lui/ori come before both loads
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2 -g
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 189-instruction N64 loader (hydro-thunder `func_801EFF50`) that walks records: a size masked with `0xFFFFFF`, a
count, and `count * 2`. Its unfilled `jal` slots mean `-g`: the same C scored 870 without it and 70 with it. The target:

    lui $v0; ori $v0; lw $v1, 0($s2); lw $a0, 8($s2); ..; addu $s5, $a0, $zero; beqz $a0; sll $fp, $s5, 1

Ours had `beqz $s5; sll $fp, $a0, 1`, and the `ori` after the loads.

The source change, and the measured result before and after (scores, the judge used):

1. `nonZero = r->count != 0; count = r->count; bytes = count * 2; ... if (nonZero)`: 70 -> 60. After `count = load`,
   cse makes the longer-lived `count` stand for the load, so no test written after the copy can read the load. The
   flag is computed before the copy, and combine folds it back into the branch.
2. The masked size in a local of its own, not in the `total` that is set three other times: 60 -> 0. sched.c's
   `birthing_insn_p` raises an insn's priority only when its register is set once; the `and` then moves, and the
   size's load is launched before the `ori` (bottom-up), as in the target.

The app recorded 0 under the per-function profile. From the old best, decomp-repair's rule
`loaded_count_test_before_copy` and then `reused_temp_split` reach 0.

Failed experiments that would otherwise be repeated:

- Every order of the statements without the flag: 325 to 410 (one load register, no copy).
- The record pointer's `data` locals set before the count's copy: 490 with the flag.
- The mask in a local (`mask = 0xFFFFFF`): 680, the loop pass hoists it to a stack slot. A bit-field for the size, or
  the mask written first: no change.

What is controlled evidence and what is one function:

One function. The cse and scheduler reasons were read from the compiler's source and its dumps.
