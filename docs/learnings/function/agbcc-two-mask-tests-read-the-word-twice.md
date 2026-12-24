---
title: agbcc two mask tests of one word, each reading it in place
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A small void GBA (Thumb) object tick that tests a key word at a fixed address with two masks,
`if ((A) & 1 || (A) & 0xE)`, then calls a callback. old_agbcc -mthumb-interwork -O2.

The source change, and the measured result before and after (scores, the judge used):

With the word in a local (`keys = *(u16 *)ADDR; if ((keys & 1) || (keys & 0xE))`) the app's judge scored 10: the
second test was `ands r1, r0; cmp r1` where the target has `ands r0, r1; cmp r0`. Writing the read in each test
(`(*(u16 *)ADDR & 1) || (*(u16 *)ADDR & 0xE)`) still loads once and scored 0. The library family
`constant_read_local_inline` makes this edit (prove_chain --families all, one step).

Failed experiments that would otherwise be repeated:

None.

What is controlled evidence and what is one function:

One function, one compiler profile.
