---
title: KMC GCC 2.7.2 -O2: a global loaded off its neighbour's address, a self call's unread parameters and a lost call hand-over
kind: function
compiler: KMC GCC 2.7.2 -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

Three N64 near-misses (32, 64 and 103 instructions; `gcc-2.7.2-kmc`, the project's own flags, no profile change) whose saved
bests were the wrong program or had the wrong declarations. Each was exact on the first plain C written from the target.

**One record, not two globals** (960 -> 0). The target holds `D_X + 0x18` in a saved register and loads `D_X` with
`lw $a0, -0x18($s3)`. As two externs GCC forms each address by itself. An earlier search had added `flag = &D_HI;` to get
the saved register, which hid the cause: the record alone ties at 960, dropping `flag` alone scores 1558, both together 0.
Reading the pointer as `*(T **)((u8 *) flag - 0x18)` was tried before and is worse (1940). The loop as a `for`
with `i++, row++` or as a guarded do-while is exact either way; `row[i].x` with no cursor is not (2095).

**A self call's unread parameters** (930 -> 0). A tree walker that keeps a mask in `$a2` and a global in `$a1` across its block
was drafted with three parameters, the self calls passing both constants. It has one parameter; the constants only took the free
argument registers. The matched caller, which passes one argument, was the hint (`signatures.py` printed it).

**A lost call hand-over** (955 -> 0). `f(a); r = g(b, 2); v = h(r, (s16) r);` was `h(f(a), (s16) g(b, 2))`: the target saves
f's result in g's delay slot. With the shared exit label inside the guarded arm and the cursor's step in the `for` header after the
counter's (the step as the body's last statement: 20) it is exact. The all-families chain stopped at 15, with the two arguments
the wrong way round.

Library: decomp-repair #6560 `pointer_global_and_neighbour_one_record` (960 -> 0 in one child), #6526
`recursive_unread_parameters_dropped` (930 -> 0 in one child), #6542 `dropped_result_and_doubled_result_two_arguments`
(955 -> 940, then the existing `goto_return_block_into_guard` 20 and `loop_tail_step_into_for` 0).
