---
title: GCC 2.96, a packet sender with two calls: the dropped argument, and callees whose unused result must be void (GBA)
kind: function
compiler: camelot-gcc -O2 -mthumb -mthumb-interwork -mcpu=arm7tdmi
evidence: verified
date: 2026-12-25
---

What the function (or case) looked like and the exact compiler and flags:

A 30-instruction Thumb function that fills a small packet header through a pointer (four `strb`, one `str`), calls one function
straight after the last store (`str r4, [r0, #4]; bl f`) and then calls `g(K, 0x102)`, the word just stored. 0x102 is built in a
saved register, `movs r4, #0x81` and later `lsls r4, r4, #1`.

The source change, and the measured result before and after (scores, the judge used; isolated judge, then the app recorded 0):

m2c's draft is 470. Two edits, each a library family already:

- `f();` is `f(p);`: 470 -> 270 (`thumb_stored_base_still_in_r0_argument`). Left over: the `lsls r4, r4, #1` one store too early, and
  `adds r1, r4, #0` before `ldr r0, =K` instead of after it.
- m2c's `M2C_UNK f(); M2C_UNK g(s32, s32);` are `void` (`discarded_result_void`, both at once): 270 -> 0. Only `f` void 210,
  only `g` void 60.

So under GCC 2.96 order rows round a call, even some lines above it, can come from a callee declared to return a word nobody reads. A
plain typed source (a record with four bytes and a word, both callees `void`, 0x102 written as a literal at both uses) was
exact at the first compile. Its copy at another address went 470 -> 270 -> 0 with the same two edits.

The saved best, tuned under agbcc (125 there), was 320 under GCC 2.96: with the argument 60, then 0 when its shared
`v = 0x102;` is written as the literal at both uses, or is set just before the word store instead of between the bytes.

Failed experiments that would otherwise be repeated:

`v = 0x102;` at the declaration or before the third byte store stays at 60. `u8` for `s8` in the stores changes nothing (270).
Record members do not replace the `void` prototypes: the typed source with `s32` callees is 270.

What is controlled evidence and what is one function:

Controlled: on one source, only the two return types switch between 270 and 0. Which pass reads the result's type was not
checked in the compiler's source; that it is the scheduler, seeing `r0` set by the call, is a hypothesis.
