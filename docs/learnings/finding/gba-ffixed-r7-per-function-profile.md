---
title: a GBA handle-resolving function that pushes r8/r9 but never r7 was exact with -ffixed-r7
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 74-instruction side-sprite spawner that resolves a u16 handle (`ldr`, `ldr`, `cmp`, `beq`, `ldrh`, `adds`), keeps the
result in `r8` and its parameter in `r9`, and saves `r4-r6` but never `r7`. `old_agbcc -mthumb-interwork -O2
-ffixed-r7`, set for that one function (the project default is unchanged).

The source change, and the measured result before and after (scores, the judge used):

The resolve written as a block with a u16 handle and a `if ((u32)h & 0x10000) o = 0;` that can never run (the handle
is zero-extended from 16 bits), with the flag: the app's judge went from 1290 (saved best, default flags) to 0
(`compiler_experiments`, applied with `suggest(function, trial_id)`).

Failed experiments that would otherwise be repeated:

Four other functions that push `r8` and not `r7` were tried with the same flag and the same resolve. None was exact, so
none had its profile changed. Scores are local ones from the app's judge (`fast_judge.py`, not submitted), each the
best of a small grid of shapes, so they are not a proof that no source is exact:

- sprite spawner with three u16 position parameters: best 1905 (parameters declared `u32` and narrowed with
  `x = (u16)x`). The target keeps one parameter on the stack and does not use `r9`; ours puts it in `r9`. Diagnostic
  only: `-ffixed-r7 -ffixed-r9 -ffixed-r10` scored 1295.
- animation starter with three resolves: the saved source with only the last resolve replaced went from 1630 to 695
  under the flag. Rows left are which register holds the byte parameter and `&` of the second global.
- two-sprite spawner: best 1660 (the saved source under the flag scored 2985).
- state change that resolves the current actor and sets a bit: best 1335; here the plain resolve (no dead `o = 0`)
  scored better than the dead-store form.

What is controlled evidence and what is one function:

One function is exact. "Pushes r8/r9 but not r7" is a reason to try `-ffixed-r7`, not a rule that the function was
built with it.

Follow-up: the animation starter, the two-sprite spawner and the three-parameter sprite spawner above are now exact with
reserved registers and a re-derived source; the state change is exact under the stock flags. See
`agbcc-r8-without-r7-plain-c-forms.md`.
