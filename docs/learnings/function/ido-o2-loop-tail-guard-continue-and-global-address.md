---
title: "IDO -O2: a loop's trailing guard as continue keeps a global's address out of the saved registers"
kind: function
compiler: ido-5.3 -O2 -mips2 -G 0 (project default ido-7.1)
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 189-instruction N64 function that walks a model's parts in a `for` loop, pushes each part's matrix on a stack, tests a point
against the part and pops, with nine values in `$s0..$s7, $fp`. `ido-5.3 -O2 -mips2 -G 0 -non_shared -Xcpluscomm
-Wab,-r4300_mul`; the project's default is ido-7.1. The target narrows every `s16` through a temporary (`sll $t8, $s2, 16;
sra $s2, $t8, 16`), which ido-7.1 does in place: the same C judged 363 under ido-7.1 and 113 under ido-5.3.

The source change, and the measured result before and after (scores, the judge used):

The typed source (fast_judge, ido-5.3) stood at 2890: the `lui/addiu` of a global that the loop reads and writes was hoisted
into `$s7`, which spilled the loop bound to the stack. The loop body ended in `if (ok || !(part->flags & 2)) { REST }`. Written as
`if (!ok && (part->flags & 2)) { continue; }` followed by REST it is exact: 2890 -> 0, recorded 0 by the app.

Smaller steps that the rest of the match needed: the quotient in a float local of its own before it is squared; the matrix
argument as an element of an array of `f32 [4][4]` (`T[i]`, not `&T[i]`, `T + i` or `base + (i << 6)`), which gives
`addu $a1, $base, $index`; the pop loop `for (j = 0; j <= n; j++) { pop(); pushed--; }` on one line (50 against 110 on
three lines, the `slt` moves); and the frame, where adjacent `s16` locals share one word of homes. decomp-repair #5278 has the
first four as `loop_tail_or_not_guard_continue`, `float_quotient_squared_through_local`, `matrix_base_shift_row_argument` and
`guarded_do_while_second_counter_one_line_for`: 113 -> 63 -> 62 -> 37 -> 17 from the saved best, then the frame by hand to 0.

A public decompilation of an earlier game by the same developer had the function's matched relatives; their locals and loop
shape were the start.

Failed experiments that would otherwise be repeated:

The global through an integer address (`*(s32 *)((u32)&G)`) and an empty `if (n > 0) { }` after the bound is loaded also stop the
hoist, but leave `$s5`/`$s6` swapped (50 at best): they stand in for the `continue`. A bit-field for the packed byte gives `sb`.
A pointer local, `u32`, `volatile` or a one-member record for the global leave the hoist (2890 to 3054). `if (i + 1 != count) { .. }
else { break; }` gives every register right (870) but puts the `break` after the loop's tail.

What is controlled evidence and what is one function:

Controlled on this function: the `continue` alone, both ways, and the two compilers on one source. That the extra join block
changes uopt's live-range priorities is a hypothesis from the output, not read in the compiler.
