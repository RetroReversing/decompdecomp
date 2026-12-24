---
title: SN 2.8.1 double pool words written as literals let record stores take the target's order
kind: function
compiler: sn-n64-281 -G0 -mips3 -O2 -mgas -meb -mcpu=VR4300 -mhard-float -mfp32
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 132-instruction N64 camera setup: eight `f64` parameters and five integer ones, a straight run of double stores into
one global record around three divisions, a call, a flag test, six members scaled. The saved C read the six pool doubles
as `extern f64 D_...` and was stuck at 658, its rows all store order and double register numbers.

The source change, and the measured result before and after (scores, the judge used):

- Three unread `s32` parameters among the `f64` ones shifted every stack load: dropped, 658 -> 635.
- The pool doubles as literals (values read from the ROM with `read_data`). A literal load has no memory dependence on the
  record's stores, so the scheduler can put the parameter stores where the target has them. Alone the score rises
  (540 -> 1350).
- Double zeros as one `f64` member and one store, not two `s32` members (the target shows the same `sw $zero` pair):
  with the `do { } while (0)` an earlier draft had around the stores 2030, without it 490.
- Single statements moved anywhere (greedy): 415, 100, 60, 0.
- The draft's argument copy, casts and `& 0xFFFF` then came out, still 0. The app's judge confirmed it (`suggest`).

Failed experiments that would otherwise be repeated:

All 720 orders of the six parameter and literal member stores, random restarts over twelve statements, pointer and byte-array
forms of the record, hoisting a pool double or a parameter into a local, and `do { } while (0)` splits at every statement
all stayed at 540 or worse while the doubles were externs.

What is controlled evidence and what is one function:

One function. The dependence explanation is a hypothesis read from the `.sched` dump, not from the compiler's source.
