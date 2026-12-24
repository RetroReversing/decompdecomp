---
title: switch arm cursor copy is indexed parameter
kind: finding
compiler: SN GCC 2.8.1 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
A 39-instruction leaf in an N64 game (`sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`): a
four-pass loop with a jump-table switch, storing through a pointer. The draft copied the parameter into a `void *`
cursor and added 4 to it at the end of every switch arm, beside the loop counter.

The source change, and the measured result before and after (scores, the judge used):
Deleting the cursor and writing each access as the parameter plus `counter * 4` (or, typed, `arg->member[i]`): 60 -> 0
on the app's judge with that one edit. The target copies the parameter into the cursor register later than the source
copy does, because the cursor is the compiler's own induction variable.

The extent first held a second function after `jr $ra; nop`; it had to be split (`split_end`) before either could match.

Failed experiments that would otherwise be repeated:
One step after the switch instead of one per arm: 655. The step in the `for` header: 965. Removing do/while(0) and
`if (0) goto` fences from the saved best: no change (60).

What is controlled evidence and what is one function:
One function.
