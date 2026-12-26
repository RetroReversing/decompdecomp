---
title: A byte temporary tested against zero is a word, or the read itself (KMC GCC 2.7.2)
kind: function
compiler: gcc-2.7.2-kmc -G0 -mips3 -mgp32 -mfp32 -O2
evidence: verified
date: 2026-12-26
---

What the function (or case) looked like and the exact compiler and flags: a 56-instruction walk over a global `s8` list that counts the
entries whose bits include a mask picked by a global mode (`switch` 0, 1, 2, default), once before the loop and once after each zero
byte. The loop ends where the next byte is -1 and returns the count there. The saved best (200) read the byte into an `s8`
temporary, stepped the pointer and tested the temporary.

The source change, and the measured result before and after (scores, the judge used): the temporary declared `s32`, 200 -> 0
(decomp-repair `narrow_widening`, one step from the saved best); or no temporary, `if (*p++ == 0)`, in a rewrite with the mode read in
the `switch` itself, 0 as well (`fast_judge.py`, then `setup.py try`).

Failed experiments that would otherwise be repeated, all in the rewrite: `while (p[1] != -1) { .. } return count;` copies the loop's
test to its end (1280), and `while (1)` with `break` and the `return` after the loop is 460. The exit has to be `return count;`
inside `while (1)`. In the saved best, dropping the local that held the mode changed nothing (200).

What is controlled evidence and what is one function: one function.
