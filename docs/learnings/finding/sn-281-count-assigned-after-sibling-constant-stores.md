---
title: A count equal to a stored constant is assigned after the stores (move v0,a2 before them)
kind: finding
compiler: sn-n64-281 -G0 -mips3 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 209-instruction N64 menu builder. One `if` arm sets `.values` of four table entries to a string, stores 7 in the
`.type` of three of them, and passes 7 as the entry count to a later call. The target has `li a2,7` early, then the
stores with `move v0,a2` before the constant ones. SN GCC 2.8.1, `-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300
-mhard-float -mfp64`.

The source change, and the measured result before and after (scores, the judge used):

`count = 7;` written first in the arm, stores of the literal 7 after it: 155 (the stores use `$a2`, no `move`).
The same statements with `count = 7;` as the arm's last one: 0 (the app's judge). Writing the stores as `= count`
or as a chain `a = b = c = count` also used `$a2` (155, 165).

Hypothesis, not read in the compiler source: with the count assigned first, cse hands its register to the later
stores; assigned last, the stores load their own constant and a pass after register allocation turns that load into a
copy of the register that already holds 7.

Failed experiments that would otherwise be repeated:

The repair `assignment_run_move` emits the exact child. `prove_chain.py --families all` missed it: it judged only the
first few children of each family and took a sibling scoring 10. Name the family to have every child judged.

What is controlled evidence and what is one function:

One function.
