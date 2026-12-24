---
title: Keep a global's address copy in the value's own register, and send a loop-crossing address to ip (old_agbcc)
kind: finding
compiler: old_agbcc -mthumb-interwork -O2
evidence: verified
date: 2026-12-24
---

What the function (or case) looked like and the exact compiler and flags:

A 226-instruction GBA option menu, old_agbcc -mthumb-interwork -O2: five resolves of a u16 handle (two of them in loops
over three records), three handles kept over an input loop. The address of the resolve's base stays in `r8`. Each use
copies it into the register that then holds the value (`mov r2, r8; ldr r2, [r2]`, `mov r0, r8; ldr r0, [r0]`), and the
address of a second global, used first after the loop, waits in `ip` while `r6` and `r7` look free. Saved best 585 after
thousands of spellings and `do { } while (0)` depths.

The source change, and the measured result before and after (scores, the judge used):

585 to 0, exact in the app. Every resolve got locals of its own (one block each), then, with the score of the exact
source when that one part is taken out again:

- **Address and value in one local, with a volatile read** (120 without `volatile`):
  `v = (u32)&gBase; v = *(vu32 *)v;`. In plain form combine folds the copy into the load, the address stays in `r8`, and
  reload picks the next register of its rotation (`mov r3, r8; ldr r2, [r3]`). That moves every later reload too, which
  is what "register rows all over the function" was. Such a row in the target is a real copy, not a reload.
- **Dead reads of those locals at the end of the function** (30 without): `i += v1 + v2;`. cse writes the name whose last
  mention comes later, so the copy is kept as the address. Flow deletes the statement.
- **In a loop, the address used a second time in a never-true arm** (60 without): `an = (u32)&gBase; b = *(vu32 *)an;
  ... if ((s32)r < 0) r = *(u32 *)an;` with `r` just loaded by `ldrh`. loop.c moves an invariant when its uses times its
  lifetime are worth it for the loop's size. With one use the first loop pass says "not desirable" (`-dL` dump) and the
  second pass moves it after the strength-reduced pointer's setup. With two uses it moves in the first pass, before it.
- **An address in `ip` over a loop** (5195 without): it conflicted with two values in `r6` and `r7`. A never-true
  arm after the loop that sets and uses both later handles (`if ((u16)i & 0x40000) { b = ..; c = ..; *c = *b; }`) makes the
  conflicts and emits nothing. The arm's result has to be stored: when it only sets locals that die, flow deletes it
  before allocation. One of the two values is not enough (4275).
- The same address has to be allocated before the handle that takes `r9`, or it takes `r9`: two nested one-shot loops round
  its load, computed from `floor_log2(refs) * refs / live` (10 without).
- **A register that reload must not use** (10 without): reload took `r6` for one `ldrb`. A never-true read of the value
  that lives in `r6` later on, placed after the `ldrb`, keeps `r6` busy over it.
- The zero of `flags |= 0x10` as a local (`f = 0x10; z = 0; f |= p->flags;`), used by the later stores (2895 without).

Failed experiments that would otherwise be repeated:

- The conflicts' arm inside the loop: the loop then has too many instructions and its constant 0x10 is not hoisted.
- The base's address in one user variable for the whole function (`an = &gBase;` before the loops): it conflicts with the
  copy gcse makes and takes a second register (5530).
- A never-true test in the resolve before a call when the next resolve reuses the address: the label ends cse's path, gcse
  does not carry a literal-pool load over a call, and the address is loaded again.

What is controlled evidence and what is one function:

One exact function, each part measured by taking it out. The loop pass's verdict and the allocation order were read in
the dumps; the reasons given for combine and cse are inferred from these scores and earlier entries. The never-true
arms and dead reads are scaffolding that makes the bytes come out, not a guess at the original source.
