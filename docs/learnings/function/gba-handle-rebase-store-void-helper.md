---
title: A handle rebased for one member store is a void helper over the slot, with a volatile u16 read
kind: function
compiler: old_agbcc -mthumb-interwork -O2
evidence: observation
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A GBA actor setup (about 230 instructions, `old_agbcc -mthumb-interwork -O2`) spawns a sprite, stores the returned
`u16` handle in a member, rebases it on the word at `0x03000000` when not null, and stores one word into the result.
The target keeps the handle in `$r0` and the base in `$r1`, adds `0x80` to `$r0` in place and loads the value after.

The source change, and the measured result before and after (scores, the judge used):

The app's judge. A `static inline` resolver returning a pointer, used as `resolve(h)->f80 = a->f10;`, scored 485 in
the saved best (with a byte-table access fixed on the way). A `void` helper taking the slot's address and the base's
address (`u32 base = *p; u32 h = (u32)*s;`), storing through `h` itself: 80 with the value in a local, 20 with the store
inside `do { } while (0)`, and 0 with the offset read as `*(vu16 *)h`. Also needed: the spawn's second argument typed
`u16` (the target's `lsls #8; lsrs #16`), and a byte table read as `(row * 12 + state) + (table + 1)` written as a
record array with array members.

Failed experiments that would otherwise be repeated:

Resolve spellings returning `u16 *`, `u32` or `Obj *` (ternary, early return, two statements, open in the case body)
all copy the handle to another register first (960 or worse). `prove_chain --families all` from 485 found nothing.

What is controlled evidence and what is one function:

One function. The `volatile` and the one-shot loop shape the allocation; they are not claims about the game's C.
Repair request 1798077759-5a2b.
