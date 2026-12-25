---
title: GCC 3.0 on the GBA keeps a pool load above the next call for a symbol's address and sinks it below for a literal one
kind: finding
compiler: GCC 3.0 (gcc-3.0-gba) -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags: a 36-instruction Thumb table search. Its head is
`push {r4, r5, r6, r7, lr}; adds r6, r0, #0; ldr r4, =0x02010030; bl strlen; adds r5, r0, #0; movs r7, #0`. The saved
m2c draft has `p = (void *)0x02010030;` first as well, but its `ldr r4` comes out below the `bl`, next to `movs`.

The rule: under GCC 3.0 a symbol's address is a read of the literal pool from the start (`mem/u (symbol_ref "*.LC0")` in the
`.rtl` dump), while a literal address stays a `const_int` set until the assembler text. The second scheduler makes a call
wait for every pending read (`flush_pending_lists`, sched-deps.c), so the symbol's load gets the call's priority (34) and stays
above it. The constant has no dependence on the call, gets priority 1 and goes behind it. So a pool load of a work-RAM address above
a call its register lives across says the source named a global.

The source change, and the measured result before and after (the isolated judge; the app recorded 0 for the typed C, and
the copy at another address was matched from it):

| C | score |
| --- | --- |
| m2c's draft | 235 |
| `extern u8 D_02010030[]; p = D_02010030;` | 25 |
| the first call given the parameter still in r0, `n = f(arg0)`, not m2c's `n = f()` | 210 |
| both | 0 |
| typed C with early returns, `WorkEntry *entry = table;` | 0 |
| the same with `(WorkEntry *)0x02010030` | 210 |

The dropped argument compiles to the same instructions. It is one reference more to the parameter, which decides whether the
parameter or the loop's counter gets `r6`.

Failed experiments that would otherwise be repeated: with the symbol but not the argument, a `while (1)` loop in place of
m2c's `goto`, early returns, and both together all stay at 25. `while (p->kind != 2)` in place of a test inside `while (1)`
copies the test to the loop's end (680 to 1125).

What is controlled evidence and what is one function: the table is one function, one edit at a time. The priorities and the
two forms of the address were read in `cc1 -da -fsched-verbose=5` dumps of the last two rows, the flush in the compiler's source.
decomp-repair #5924 has both edits: `thumb_walked_literal_pointer_symbol`, `thumb_untouched_parameter_into_empty_first_call`.
