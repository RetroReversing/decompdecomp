---
title: A copied local keeps its own register when the first local's last use comes later (KMC GCC 2.7.2)
kind: finding
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-29
---

What the function (or case) looked like and the exact compiler and flags:

A 505-instruction N64 object drawer. The target loads a flags word into `$s1`, copies it (`move $s0, $s1`), tests `$s1` in the
first blocks and `$s0` everywhere else. Ours, written `s32 a = p->flags; s32 b = a;`, kept one register, whichever name each
test used.

The source change, and the measured result before and after (scores, the judge used):

`cse.c`, `make_regs_eqv`: of two equal registers the one whose last use (a set counts) comes later in the function stands for
both in the block. When that is the copy, every use of the first register is replaced and the copy disappears. So the first
local needs a mention after the copy's last use. Ending the function `a = 0; return a;` in place of `return 0;` gives it, and
the set leaves no instruction: 275 -> 0 (the app's judge, then the app). decomp-repair rule `copied_local_reused_for_final_zero`.

Failed experiments that would otherwise be repeated:

- All 64 assignments of the two names to the six groups of tests, with seven ways to write the two declarations: 45 at best.
- The set-up as a `static inline` function with the flags as a parameter: 965 (it keeps the copy, but the spills move).
- An empty `if (a & K) { }` at the end: 275, the test never reaches the compiler's register scan.
- `a = f(..); return a;` in the other returning arm: 90, the two registers exchanged.

What is controlled evidence and what is one function:

The replacement was read in the `.rtl` and `.cse` dumps of this one function. Which statement the original source had there
is not known: any late use of the first local that leaves no code would do.
