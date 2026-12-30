---
title: agbcc o1 reused variable takes add operand order
kind: finding
compiler: agbcc -mthumb-interwork -O1
evidence: verified
date: 2026-12-30
---

What the functions looked like: three 38-instruction script handlers (`agbcc -mthumb-interwork -O1`, the level of
their matched neighbours) that push a halfword on a byte stack, call through and pop. One row differed: target
`adds r0, r1, r0` (offset plus base, into the base's register), ours `adds r0, r0, r1`.

The source change: the address summed as integers, `(u32) off + (u32) base`, and `off` given a second life after the
call (`off = (u32) ctx->vm;`, used for the pop). Score 5 -> 0 on all three.

Failed: `off + base` with a single-use `off` (the registers of the two loads exchange, 15); pointer plus integer in any
order (the pointer is put first, 5); `base += off` (5); typed records for the stack members (65).

What decides it (hypothesis, not read in the compiler source): a variable with two lives is left to the global
allocator, so local allocation cannot tie the sum to it and ties it to the base. The repair is decomp-repair's
`thumb_offset_variable_reused_for_reloaded_pointer`.
