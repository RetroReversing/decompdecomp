---
title: Thumb reload rotates r0-r2 function-wide; a constant held in a spilled local spends one step
kind: finding
compiler: old_agbcc -mthumb-interwork -O2 (GBA)
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A ~250-instruction goto-loop screen function, `old_agbcc -mthumb-interwork -O2`, at 115 with register rows only: the
reload scratch registers (`mov r1, sl`, `movs r2, #0`, `add r0, sp, #8`) ran one step off the target at several
places. reload1.c `allocate_reload_reg` takes spill registers round-robin from `last_spill_reg`, which is not reset
between instructions, so one reload more or fewer anywhere moves every later choice. A constant held in a local that
gets no hard register is rematerialised by reload at its use: the same `movs` (or `movs; negs`), one more step.

The source change, and the measured result before and after (scores, the judge used):

The app's judge, 115 -> 0, three edits together:
- `neg = -0x78;` before the loop, `*ofs = neg;` for `*ofs = -scroll;` (alone with the guard absent: 120);
- `lk = 0x78;` at the top of the function, `k = lk;` for `k = 0x78;` (alone: 165);
- a never-true `if ((u32)rec.m6 & 0x10000) {}` on a u16 member before the loop's tail stores (alone: 55).
Without the first edit 105, without the second 60, without the third 60.

Failed experiments that would otherwise be repeated:

Set just before the loop, the `0x78` local took a hard register and displaced the zero in `sl` (3965). `prove_chain.py
--families all` (1040 children) and about 3,000 hand spellings (statement order, widths, identical arms, more
never-true tests) stayed at 55 or above.

What is controlled evidence and what is one function:

One function. The round-robin is read from the compiler source; that the constant locals act through reload
rematerialisation is inferred from the unchanged instructions and the moved registers (no reload dump was compared).
