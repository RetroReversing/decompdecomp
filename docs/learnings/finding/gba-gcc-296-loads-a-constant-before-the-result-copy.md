---
title: GCC 2.96 on the GBA: a call's constant argument loaded before the last result is copied, not only r3 first
kind: finding
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 21-instruction Thumb function in a game set to `agbcc -mthumb-interwork -O2`: `t = f(); v = g(t << 8, 0x40000) * 100;`, then a
clamp and a shift. The draft was 70, with every instruction right and two kinds of row left:

- register rows: `movs r3, #0x64; muls r0, r3, r0` in the target, `r1` in ours;
- reordered rows: right after `bl f` the target has `movs r1, #0x80; adds r4, r0, #0; lsls r0, r4, #8; lsls r1, r1, #0xb`, where
  agbcc puts `movs r1` after `lsls r0`, beside its shift.

The source change, and the measured result before and after (scores, the judge used):

None. The same C under `camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi` (GCC 2.96) is exact: 70 -> 0, by a compiler trial
applied in the app. Its copy at another address in the same ROM, also 70, was exact the same way. `-mthumb` is needed: agbcc's
own flags don't have it. So a near miss that also has reordered rows, not only `r3` ones, is worth one trial under GCC 2.96.

Failed experiments that would otherwise be repeated:

Under agbcc, in the isolated judge: the first call written in the argument, inline helpers for the divide and the multiply, and
the result in a second local all stay at 70. `v *= 100;` and a local for 100 set after the call give 190. The constants in locals
set before the first call give 305 to 745. `prove_chain.py --families all` judged 42 children, none better than 70.

What is controlled evidence and what is one function:

One function and its copy, with only the compiler changed. `r3` first is GCC 2.96's register order; that the two
reordered rows come from its second scheduler is a hypothesis, not checked in its source.
