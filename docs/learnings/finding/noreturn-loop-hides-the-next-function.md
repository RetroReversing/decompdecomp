---
title: noreturn loop hides the next function
kind: finding
compiler: SN GCC 2.8.1 -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:
One extent of 30 instructions in an N64 game (`sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp64`)
was open for 19 attempts. Its first 8 words are a thread body, `while (1) { flag = f(); }`: the compiler writes no
epilogue and no `jr ra` at all (`j` back with the store in its slot). The next word is a fresh prologue of the thread's
creator, which passes the loop's address to `osCreateThread`. The boundary check gave no warning.

The source change, and the measured result before and after (scores, the judge used):
No C change: split the extent after the loop's delay slot (`propose_change` action `split_end`). Both halves then
matched on the app's judge at the first compile (saved best before: 2063).

Failed experiments that would otherwise be repeated:
None beyond earlier releases without a compile. Applying the split twice answered "The project or original image
changed" while other agents worked; the third identical request applied.

What is controlled evidence and what is one function:
One function. That SN GCC omits the epilogue after a loop with no exit is what this target shows; an IDO build keeps a
dead epilogue instead (see ido-infinite-loop-epilogue-alignment.md).
