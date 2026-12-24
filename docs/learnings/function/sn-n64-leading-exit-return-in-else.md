---
title: SN GCC 2.8.1 keeps the loop test at the head only when the exit return is the else arm
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 32-instruction N64 function walking a list and calling a virtual method on each entry, returning 0 on the first
refusal and 1 at the end. The target tests the count at the head (`slt; beqz out`), runs the body, leaves with
`bnez next; j out; move $v0,$zero` and returns to the head with `j` (the step in its delay slot). sn-n64-281
`-G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`.

The source change, and the measured result before and after (scores, the judge used):

`for (i = 0;; i++) { if (i >= n) { return 1; } ...body with `return 0`... }` (510, the app's judge run standalone)
to `for (i = 0;; i++) { if (i < n) { ...body... } else { return 1; } }` (0; also 0 as `while (1)` with `i++` at the
body's end). The library rule `loop_leading_return_into_else` (decomp-repair #5326) makes the `for` child from the
510 form.

Failed experiments that would otherwise be repeated:

Under the same profile: a plain `for`/`while (i < n)` 1725 (the test is rotated to the foot); `if (i >= n) return 1;`
first in any loop spelling 510; `break` to a shared `return r` 2872; exit `goto` to a label after the loop 510 for the
`return 0` exit, but 0 when the `return 1` exit is the `goto` (`goto one;`); gcc-2.7.2-kmc -O2 956 and sn-n64-272-0006
670 from the 510 form.

What is controlled evidence and what is one function:

The before/after scores are controlled judge runs on one function. That the compiler's loop-end handling is the
reason is a hypothesis (no SN source).
