---
title: const pointee loads scheduled above prologue saves
kind: finding
compiler: gcc-2.7.2-kmc
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags: a 393-instruction N64 particle spawner,
gcc-2.7.2-kmc `-G0 -mips3 -mgp32 -mfp32 -O2 -g`. The target loads matrix and record fields through its pointer
parameters before most of the prologue's `sw`/`sdc1` register saves; ours put every save first.

The source change, and the measured result before and after (scores, the judge used): the `.sched2` dump shows each
body load through a plain pointer depending on every save. Reading through `const` pointees (`const` record
parameters, and `const` pointer locals holding member addresses such as `const f32 (*mtx)[3] = obj->xform.mtx;`)
removes the dependency: the app's judge 3715 -> 3015 (element pointer and matrix local) -> 1475 (plus both record
parameters and the previous-point local). Statement moves then gave 20 and one more reorder 0.

Failed experiments that would otherwise be repeated: the second record parameter alone `const` scored worse (3820),
the element pointer alone no change. Statement-order permutations without `const` stopped at 3715.

What is controlled evidence and what is one function: one function; the dependency is read from the scheduler dump.
